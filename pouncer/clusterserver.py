"""POUNCer as a small DX cluster: N1MM's Telnet window (or any cluster
client) connects to it and gets the spots POUNCer collects.

**Relay** = the switch for this output: on = every spot of the sources
switched on with the Spots buttons (RBN, Telnet, HTTP, Cluster) goes out to
the clients as a standard ``DX de`` line; off = nothing goes out. The relay
opens **no connection of its own**. What a client sends after login (``DX
...`` spots, ``sh/dx``, filters) goes over POUNCer's own telnet connection
to the cluster (Telnet / Telnet 2 on) via ``send_upstream(line)``, and that
connection's other lines (answers, announcements) come back with
``to_clients(line)``. No telnet connection = a note, nothing sent.

``[cluster] enabled = true`` (Settings > Cluster server), TCP ``port`` 10000.
A client gets ``login:``, sends its call, and from then on the spots.
``bye`` closes; ``sh/dx`` without a telnet connection = POUNCer's last spots.

Spots that came **from N1MM** are never served (no loop). And the app asks
``echo(call, freq)`` for every spot N1MM broadcasts: one we served in the
last minutes is our own coming back and is ignored.
"""

from __future__ import annotations

from . import logclean

import logging
import queue
import re
import socket
import sys
import threading
import time
from collections import deque

from . import traffic

log = logging.getLogger(__name__)

MAX_CLIENTS = 10
HISTORY = 30            # sh/dx: the last spots again
ECHO_S = 600            # a spot N1MM sends back within this time = our own
DUP_S = 60              # the same call / frequency / spotter again within this: not resent
CLIENT_PENDING_BYTES = 128 * 1024
CLIENT_PENDING_ITEMS = 256
CLIENT_IO_TIMEOUT_S = 1.0


def dx_line(spotter: str, freq_khz: float, call: str, comment: str, time_utc: str) -> str:
    """One spot in DXSpider's format, e.g.
    ``DX de S53WW-#:    14025.0  DL1ABC       CW 23 dB 28 WPM CQ             1200Z``"""
    hhmm = (time_utc or time.strftime("%H%MZ", time.gmtime())).rstrip("Zz")[:4]
    head = f"DX de {spotter[:9] + ':':<10}"
    return f"{head}{freq_khz:>9.1f}  {call[:12]:<12} {comment[:30]:<30} {hhmm}Z"


def spot_comment(spot) -> str:
    """'CW 23 dB 28 WPM CQ' from a Spot's fields (what RBN's lines carry)."""
    parts = [spot.mode or ""]
    if spot.snr is not None:
        parts.append(f"{spot.snr} dB")
    if spot.wpm is not None:
        parts.append(f"{spot.wpm} WPM")
    if spot.spot_type:
        parts.append(spot.spot_type)
    return " ".join(p for p in parts if p)


def strip_telnet(data: bytes) -> bytes:
    """Drop telnet option negotiation (IAC ...) from what a client sends."""
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == 255:                       # IAC
            if i + 1 < len(data) and data[i + 1] in (251, 252, 253, 254):
                i += 3                     # WILL / WONT / DO / DONT + option
            else:
                i += 2
            continue
        out.append(b)
        i += 1
    return bytes(out)


DX_RE = re.compile(r"^DX de\s+(\S+?):?\s+(\d+(?:\.\d+)?)\s+(\S+)\s*(.*?)\s*(?:(\d{4})Z.*)?$")


def parse_dx(line: str) -> dict | None:
    """A cluster's 'DX de' line -> N1MM-like spot packet (call, freq_khz,
    spotter, comment) for the app; None for anything else."""
    m = DX_RE.match(line.strip())
    if not m:
        return None
    try:
        freq = float(m.group(2))
    except ValueError:
        return None
    return {"call": m.group(3).upper(), "freq_khz": freq, "spotter": m.group(1).rstrip(":"),
            "comment": m.group(4).strip(), "action": "add", "mode": ""}



_LINE_CALL = re.compile(r"DX de\s+\S+?:?\s+\d+(?:\.\d+)?\s+(\S+)")
PUBLISHED_LOG = ""          # cache/published.log (set by the app): every line to port 10000
PUBLISHED_MAX = 5_000_000


@logclean.serialized("published.log")
def log_published(line: str, note: str = "") -> None:
    """One line per spot sent to port 10000 (v0.7.250): UTC time, the exact
    line N1MM got - or 'NOT SENT (why)' for one the last check stopped."""
    if not PUBLISHED_LOG:
        return
    try:
        import os
        if os.path.exists(PUBLISHED_LOG) and os.path.getsize(PUBLISHED_LOG) > PUBLISHED_MAX:
            os.replace(PUBLISHED_LOG, PUBLISHED_LOG + ".1")
        with open(PUBLISHED_LOG, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()) + "\t"
                     + (note + "\t" if note else "") + line + "\n")
    except OSError:
        pass


def line_call_ok(line: str) -> bool:
    """The call in the line itself (the word after the frequency) is a
    callsign - what N1MM will read, not only what POUNCer thinks it is."""
    from .rbn import plausible_call
    m = _LINE_CALL.match(line or "")
    return bool(m) and plausible_call(m.group(1))

class _Client:
    def __init__(self, sock: socket.socket, addr) -> None:
        self.sock = sock
        self.addr = addr
        self.call = ""
        self.lock = threading.Lock()
        self.mid_line = False                     # the last bytes sent ended mid-line
        self.closed = False
        self._pending_bytes = 0
        self._output: queue.Queue = queue.Queue(maxsize=CLIENT_PENDING_ITEMS)
        self._stop = threading.Event()
        self.sock.settimeout(CLIENT_IO_TIMEOUT_S)
        self._writer = threading.Thread(target=self._write_loop, name="cluster-output", daemon=True)
        self._writer.start()

    def send(self, text: str) -> bool:
        return self.send_raw(text.encode("latin-1", "replace").replace(b"\xff", b"\xff\xff"))

    def send_raw(self, data: bytes, own_line: bool = False) -> bool:
        """Queue without socket waits; disconnect a client that falls behind."""
        with self.lock:
            if self.closed:
                return False
            if self._pending_bytes + len(data) <= CLIENT_PENDING_BYTES:
                try:
                    self._output.put_nowait((data, own_line))
                except queue.Full:
                    pass
                else:
                    self._pending_bytes += len(data)
                    return True
        self.close()
        return False

    def _write_loop(self) -> None:
        try:
            while not self._stop.is_set():
                try:
                    data, own_line = self._output.get(timeout=0.1)
                except queue.Empty:
                    continue
                size = len(data)
                if own_line and self.mid_line:
                    data = b"\r\n" + data
                self.sock.sendall(data)
                if not own_line:
                    self.mid_line = not data.endswith((b"\n", b"\r"))
                else:
                    self.mid_line = False
                with self.lock:
                    self._pending_bytes -= size
                self._output.task_done()
        except OSError:
            pass
        finally:
            self.close()

    def close(self, drain: bool = False) -> None:
        # Only the client's command thread requests a brief graceful drain
        # ("bye"). Publishing and GUI shutdown never wait for the network.
        if drain:
            until = time.monotonic() + 0.2
            while not self.closed and self._pending_bytes and time.monotonic() < until:
                self._stop.wait(0.005)
        with self.lock:
            self.closed = True
        self._stop.set()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


class ClusterServer:
    def __init__(self, port: int = 10000, host: str = "0.0.0.0", node: str = "POUNCER",
                 version: str = "", relay=None, send_upstream=None) -> None:
        self.port, self.host = int(port), host
        self.relay = relay or (lambda: True)        # () -> bool: spots go out
        self.send_upstream = send_upstream          # (line) -> "" sent / why not
        self.node = node
        self.version = version
        self.clients: list[_Client] = []
        self._lock = threading.Lock()
        self._history: deque[str] = deque(maxlen=HISTORY)
        self._served: dict[tuple[str, int], float] = {}     # (call, freq*10) -> when
        self._dups: dict[tuple[str, int, str], float] = {}
        self._sock: socket.socket | None = None
        self._stop = threading.Event()
        self.error = ""
        self.sent = 0

    # ---- start / stop -----------------------------------------------------------
    def start(self) -> bool:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if sys.platform == "win32":     # Windows: no second server on the same port
                s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", 0) or
                             socket.SO_REUSEADDR, 1)
            else:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((self.host, self.port))
            s.listen(5)
            s.settimeout(1.0)
        except OSError as exc:
            s.close()
            self.error = f"TCP {self.port} busy? {exc}"
            log.warning("cluster server: %s", self.error)
            return False
        self._sock = s
        threading.Thread(target=self._accept_loop, name="cluster-server", daemon=True).start()
        log.info("cluster server listening on %s:%d", self.host, self.port)
        traffic.emit("server", f"listening on TCP {self.port}")
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        with self._lock:
            clients, self.clients = self.clients, []
        for c in clients:
            c.close()

    def client_count(self) -> int:
        with self._lock:
            return sum(1 for c in self.clients if c.call)

    def relay_connected(self) -> bool:
        """(No connection of its own any more.)"""
        return False

    # ---- clients ------------------------------------------------------------------
    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                sock, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            with self._lock:
                full = len(self.clients) >= MAX_CLIENTS
            if full:
                try:
                    sock.settimeout(CLIENT_IO_TIMEOUT_S)
                    sock.sendall(b"Sorry, too many connections.\r\n")
                    sock.close()
                except OSError:
                    pass
                continue
            threading.Thread(target=self._serve, args=(sock, addr), name="cluster-client",
                             daemon=True).start()

    def _prompt(self, c: _Client) -> str:
        return f"{c.call or 'N0CALL'} de {self.node} >\r\n"

    def _serve(self, sock: socket.socket, addr) -> None:
        c = _Client(sock, addr)
        with self._lock:
            self.clients.append(c)
        log.info("cluster server: %s:%s connected", *addr)
        try:
            c.send(f"POUNCer {self.version} DX cluster\r\n\r\nlogin: ")
            buf = b""
            while not self._stop.is_set():
                try:
                    data = sock.recv(1024)
                except socket.timeout:
                    continue
                if not data:
                    break
                buf += strip_telnet(data)
                while b"\n" in buf or b"\r" in buf:
                    cut = min(i for i in (buf.find(b"\n"), buf.find(b"\r")) if i >= 0)
                    line = buf[:cut].decode("ascii", "replace").strip()
                    buf = buf[cut + 1:]
                    if not line:
                        continue
                    if not self._command(c, line):
                        return
                if len(buf) > 4096:
                    buf = b""
        except OSError:
            pass
        finally:
            c.close(drain=not self._stop.is_set())
            with self._lock:
                if c in self.clients:
                    self.clients.remove(c)
            try:
                sock.close()
            except OSError:
                pass
            log.info("cluster server: %s (%s) left", c.call or "?", addr[0])
            traffic.emit("server", f"{c.call or '?'} {addr[0]} left")

    def _command(self, c: _Client, line: str) -> bool:
        """One line from a client; False = close the connection."""
        if not c.call:
            c.call = line.split()[0].upper()[:12]
            traffic.emit("server", f"{c.call} {c.addr[0]} logged in")
            log.info("cluster server: %s logged in from %s", c.call, c.addr[0])
            c.send(f"Hello {c.call}, this is {self.node} (POUNCer {self.version}): the spots "
                   f"of POUNCer's sources" + ("" if self.relay() else
                                              " - Relay is off, nothing goes out now")
                   + f".\r\n{self._prompt(c)}")
            return True
        cmd = line.lower()
        traffic.emit("server", f"{c.call}: {line[:60]}")
        if cmd in ("bye", "quit", "q", "b", "exit"):
            c.send("73\r\n")
            return False
        if cmd.startswith("dx ") and not self.relay():
            # Relay off (v0.7.207: the only switch): nothing goes either way -
            # say so, else N1MM's spot looks sent
            traffic.emit("server", f"{c.call}: spot kept local (Relay off)")
            c.send(f"*** POUNCer: spot not sent - Relay is off\r\n{self._prompt(c)}")
            return True
        if self.relay() and self.send_upstream is not None:
            why = self.send_upstream(line)            # over POUNCer's telnet connection
            if not why:
                return True
            if not cmd.startswith(("sh/dx", "show/dx", "sh dx")):
                c.send(f"*** POUNCer: not sent - {why}\r\n{self._prompt(c)}")
                return True
        if cmd.startswith(("sh/dx", "show/dx", "sh dx")):
            with self._lock:
                last = list(self._history)
            c.send("".join(reversed([f"{x}\r\n" for x in last])) + self._prompt(c))
            return True
        c.send(self._prompt(c))
        return True

    def to_clients(self, line: str) -> None:
        """A line from POUNCer's telnet connection that isn't a spot (an
        answer to a client's command, an announcement): to the clients
        while Relay is on."""
        if not self.relay() or not line.strip():
            return
        with self._lock:
            clients = [c for c in self.clients if c.call]
        data = (line.rstrip("\r\n") + "\r\n").encode("ascii", "replace")
        for c in clients:
            c.send_raw(data, own_line=True)

    # ---- spots ----------------------------------------------------------------------
    def publish(self, spot) -> bool:
        """Send a spot to every logged-in client (any thread). Never one from
        N1MM; the same call / frequency / spotter once a minute."""
        if getattr(spot, "source", "") == "n1mm" or self._sock is None or not self.relay():
            return False
        now = time.time()
        key = (spot.dxcall.upper(), int(round(spot.freq_khz * 10)))
        dup = key + (spot.spotter.upper(),)
        with self._lock:
            if not getattr(spot, "collector_selected", False) and now - self._dups.get(dup, 0.0) < DUP_S:
                return False
            self._dups[dup] = now
            self._served[key] = now
            # sweep at most every 10 s (v0.7.188): with 10 minutes of spots
            # kept (> 5000 in a contest) it ran on EVERY spot - 1.3 ms each
            if len(self._served) > 5000 and now - getattr(self, "_swept", 0.0) > 10:
                self._swept = now
                for k in [k for k, t in self._served.items() if now - t > ECHO_S]:
                    del self._served[k]
                for k in [k for k, t in self._dups.items() if now - t > DUP_S]:
                    del self._dups[k]
            line = getattr(spot, "raw_line", "") or dx_line(
                spot.spotter, spot.freq_khz, spot.dxcall, spot_comment(spot), spot.time_utc)
            if not line_call_ok(line):        # e.g. 'C': never to N1MM (v0.7.250)
                bad = line
                line = ""
            else:
                self._history.append(line)
            clients = [c for c in self.clients if c.call]
        if not line:
            log_published(bad, "NOT SENT (no callsign after the frequency)")
            traffic.emit("server", "not sent - no callsign after the frequency: " + bad)
            return False
        log_published(line)
        data = (line + "\r\n").encode("latin-1", "replace").replace(b"\xff", b"\xff\xff")
        if traffic._sink is not None and clients:     # console open: what N1MM gets (v0.7.211)
            traffic.emit("server >", line)
        gone = [c for c in clients if not c.send_raw(data, own_line=True)]
        if gone:
            with self._lock:
                for c in gone:
                    if c in self.clients:
                        self.clients.remove(c)
        self.sent += 1
        return True

    def echo(self, call: str, freq_khz: float, tolerance_khz: float = 0.3) -> bool:  # noqa: D401
        """Is this (from N1MM's broadcast) a spot we served lately - our own
        coming back through N1MM's telnet?"""
        now = time.time()
        c = call.upper()
        f10 = int(round(freq_khz * 10))
        tol = int(round(tolerance_khz * 10))
        with self._lock:
            for df in range(-tol, tol + 1):
                t = self._served.get((c, f10 + df))
                if t is not None and now - t < ECHO_S:
                    return True
        return False
