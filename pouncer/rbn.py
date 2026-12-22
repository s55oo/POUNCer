"""Reverse Beacon Network telnet client and spot parser (standard library only)."""

from __future__ import annotations

from . import traffic

import logging
import calendar
import queue
import functools
import re
import socket
import threading
import time
from dataclasses import dataclass
from typing import Iterable

log = logging.getLogger(__name__)

# Spot modes we can follow, in display order.
MODES = ("CW", "RTTY", "FT8", "FT4")
# RBN serves CW/RTTY on one port and FT8/FT4 on another.
_CW_PORT_MODES = {"CW", "RTTY"}
_FT8_PORT_MODES = {"FT8", "FT4"}

IAC = 255
DONT = 254
DO = 253
WONT = 252
WILL = 251
SB = 250
SE = 240


class TelnetFilter:
    """Strips telnet control sequences and answers option negotiation."""

    def __init__(self) -> None:
        self._state = 0
        self._verb = 0

    def feed(self, data: bytes) -> tuple[bytes, bytes]:
        out = bytearray()
        reply = bytearray()
        for b in data:
            if self._state == 0:
                if b == IAC:
                    self._state = 1
                else:
                    out.append(b)
            elif self._state == 1:
                if b == IAC:
                    out.append(IAC)
                    self._state = 0
                elif b in (WILL, WONT, DO, DONT):
                    self._verb = b
                    self._state = 2
                elif b == SB:
                    self._state = 3
                else:
                    self._state = 0
            elif self._state == 2:
                if self._verb == WILL:
                    reply += bytes((IAC, DONT, b))
                elif self._verb == DO:
                    reply += bytes((IAC, WONT, b))
                self._state = 0
            elif self._state == 3:
                if b == IAC:
                    self._state = 4
            elif self._state == 4:
                self._state = 0 if b == SE else 3
        return bytes(out), bytes(reply)


@dataclass(slots=True)
class Spot:
    dxcall: str
    freq_khz: float
    mode: str
    snr: int | None
    wpm: int | None
    spot_type: str
    spotter: str
    time_utc: str
    received: float
    source: str = ""          # "n1mm" = came from N1MM (never served back to it)
    mode_guessed: bool = False  # a person's spot without a mode word (band plan)
    quality: int = 0          # Q:n of a merged skimmer spot (S53ZO's spot-collector), 0 = none
    confidence: int = -1      # 0 - 100 from the collector's evidence (v0.7.251), -1 = none
    receivers: int = 0        # distinct receivers that reported him there lately

    raw_line: str = ""        # original wire suffix survives correction and forwarding
    arrived: float = 0.0      # local reception time, distinct from upstream observation age
    feed_id: str = ""
    feed_epoch: str = ""
    history: bool = False
    collector_routed: bool = False
    collector_selected: bool = False
    collector_corrected: bool = False
    collector_backed: bool = False

    @property
    def key(self) -> tuple[str, int]:
        return (self.dxcall.upper(), int(round(self.freq_khz * 10)))


def ports_for_modes(
    modes: Iterable[str], cw_port: int, ft8_port: int
) -> set[int]:
    """Return the RBN ports needed to follow the given modes."""
    wanted = {m.strip().upper() for m in modes}
    ports: set[int] = set()
    if wanted & _CW_PORT_MODES:
        ports.add(cw_port)
    if wanted & _FT8_PORT_MODES:
        ports.add(ft8_port)
    return ports


def _to_int(token: str) -> int | None:
    try:
        return int(token)
    except (TypeError, ValueError):
        return None


# The NCDXF / IARU International Beacon Project (ncdxf.org/beacon): 18
# beacons taking turns on five frequencies, 10 s each, every 3 minutes.
NCDXF_BEACONS = frozenset((
    "4U1UN", "VE8AT", "W6WX", "KH6RS", "ZL6B", "VK6RBP", "JA2IGY", "RR9O", "VR2B",
    "4S7B", "ZS6DN", "5Z4B", "4X6TU", "OH2B", "CS3B", "LU4AA", "OA4B", "YV5B"))
NCDXF_KHZ = (14100.0, 18110.0, 21150.0, 24930.0, 28200.0)
NCDXF_TOL_KHZ = 0.5          # skimmers read the beacons a few 100 Hz off


def ncdxf_beacon(call: str, khz: float) -> bool:
    """One of the 18 NCDXF beacons ON a beacon frequency: for sure the
    beacon. The same call elsewhere (4U1UN on 14025) is a real station."""
    base = (call or "").upper().split("/")[0]
    if base not in NCDXF_BEACONS:
        return False
    try:
        k = float(khz)
    except (TypeError, ValueError):
        return False
    return any(abs(k - f) <= NCDXF_TOL_KHZ for f in NCDXF_KHZ)


def beacon_why(spot: Spot) -> str:
    """Why this spot is a beacon ("" = it is not one)."""
    return _beacon_why(spot.dxcall, spot.freq_khz, spot.spot_type, spot.mode)


@functools.lru_cache(maxsize=32768)
def _beacon_why(call: str, khz: float, spot_type: str, mode: str = "") -> str:
    # cached (v0.7.182): the list asks it for every spot on every refresh
    if ncdxf_beacon(call, khz):
        return "NCDXF beacon on its frequency"
    if spot_type in ("BEACON", "NCDXF"):
        return f"spot type {spot_type}"
    if (mode or "").upper() == "BCN":    # a skimmer's own beacon detection (v0.7.232)
        return "mode BCN"
    if (call or "").upper().endswith("/B"):
        return "call ends in /B"
    return ""


def is_beacon(spot: Spot) -> bool:
    """Beacon spot: type BEACON / NCDXF (IBP), a ".../B" callsign, or one of
    the NCDXF beacons on a beacon frequency (v0.7.177)."""
    return bool(beacon_why(spot))


_DB_RE = re.compile(r"^-?\d{1,2}dB$")
_Q_RE = re.compile(r"^Q:(\d+)", re.IGNORECASE)
_WPM_RE = re.compile(r"^\d{1,2}WPM$")
# a skimmer line's mode word; anything else there (a time "0724Z", "[-POTA-]",
# "tnx") = not a skimmer spot but a person's, read by parse_cluster_spot (v0.7.211)
# "BCN" = a skimmer's own beacon detection, not a radio mode (v0.7.232) -
# kept as the spot's mode so beacon_why() can still see it; is_beacon() takes
# it from there (not a real mode, so it never reaches normalize_mode() for
# contest purposes - the spot is dropped first).
_MODE_RE = re.compile(r"^(?:CW|RTTY|FT8|FT4|SSB|USB|LSB|AM|FM|JS8|DIGI|BCN|"
                      r"[BQ]?PSK\d*|MSK\d*|FSK\d*|JT\d+[A-Z]?|Q65|OLIVIA\d*)$")


def set_spot_mode(spot: Spot, mode: str) -> None:
    """Relabel only a verified mode token, preserving the source comment.

    Human spots may lack that token; insert it rather than replacing prose.
    Called when POUNCer changes its interpretation after receiving a report.
    """
    if spot.raw_line and spot.mode != mode:
        match = re.match(r"^(DX de\s+\S+:\s+\d+(?:\.\d+)?\s+\S+)(\s*)(.*)$", spot.raw_line)
        if match:
            tail = match.group(3)
            token = re.match(r"\S+", tail)
            if token is not None:
                start = match.start(3)
                end = start + token.end() if _MODE_RE.fullmatch(token.group().upper()) else start
                replacement = mode if end > start else mode + " "
                spot.raw_line = spot.raw_line[:start] + replacement + spot.raw_line[end:]
            else:
                spot.raw_line += ("" if match.group(2) else " ") + mode
    spot.mode = mode



def plausible_call(call: str) -> bool:
    """A callsign has at least 3 characters with a letter AND a digit -
    a skimmer's busted 'C' / 'CQ' / 'TEST' is not one (v0.7.249)."""
    c = (call or "").strip().upper()
    return len(c) >= 3 and any(ch.isalpha() for ch in c) and any(ch.isdigit() for ch in c)

def parse_spot(line: str) -> Spot | None:
    """Parse one AR-Cluster style RBN spot line, or return None."""
    line = line.rstrip("\r\n")
    if not line.startswith("DX de"):
        return None
    tok = line.split()
    if len(tok) < 6:
        return None
    spotter = tok[2].rstrip(":")
    try:
        freq = float(tok[3])
    except ValueError:
        return None
    dxcall = tok[4]
    mode = tok[5]
    if not _MODE_RE.match(mode.upper()):
        return None
    rest = tok[6:]

    snr = None
    wpm = None
    for idx, tok_s in enumerate(rest):
        if tok_s == "dB" and idx:
            snr = _to_int(rest[idx - 1])
        elif tok_s == "WPM" and idx:
            wpm = _to_int(rest[idx - 1])
        elif snr is None and _DB_RE.match(tok_s):        # "9dB" (DXSpider / azure)
            snr = _to_int(tok_s[:-2])
        elif wpm is None and _WPM_RE.match(tok_s):       # "28WPM"
            wpm = _to_int(tok_s[:-3])

    spot_type = ""
    for marker in ("CQ", "NCDXF", "BEACON"):
        if marker in rest:
            spot_type = marker
            break

    time_utc = next((word for word in reversed(rest)
                     if re.fullmatch(r"(?:[01]\d|2[0-3])[0-5]\dZ", word)), "")
    quality = 0
    for tok_s in rest:              # "Q:9*+" = merged from 9 skimmers (spot-collector)
        qm = _Q_RE.match(tok_s)
        if qm:
            quality = int(qm.group(1))
            break

    return Spot(
        dxcall=dxcall,
        freq_khz=freq,
        mode=mode,
        snr=snr,
        wpm=wpm,
        spot_type=spot_type,
        spotter=spotter,
        time_utc=time_utc,
        received=time.time(),
        quality=quality,
        raw_line=line.rstrip("\r\n"),
    )


_MONTHS = {m: i for i, m in enumerate(
    ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}
_HIST_RE = re.compile(
    r"(?:^|\s)(\d+\.\d+)\s+(\S+)\s+(\d{1,2})-([A-Za-z]{3})-(\d{4})\s+(\d{4})Z\s+(.*?)\s*<([^>]+)>\s*$")


def parse_history(line: str, now: float | None = None) -> Spot | None:
    """One line of the cluster's SH/DX answer (the last spots, sent once
    after login), e.g.
    ``  14025.0  K1ABC    13-Oct-2026 1159Z  CW 23 dB 28 WPM CQ   <S53WW-#>``.
    ``received`` is the spot's own time, so old ones fade / expire as usual."""
    # search, not match: a prompt without a newline can stand in front
    m = _HIST_RE.search(line.rstrip("\r\n"))
    if not m:
        return None
    freq_s, call, day, mon, year, hhmm, comment, spotter = m.groups()
    month = _MONTHS.get(mon.upper())
    if not month:
        return None
    try:
        t = calendar.timegm((int(year), month, int(day), int(hhmm[:2]), int(hhmm[2:]), 0))
        freq = float(freq_s)
    except (ValueError, OverflowError):
        return None
    now = time.time() if now is None else now
    rest = comment.split()
    mode = rest[0] if rest else ""
    snr = wpm = None
    for idx, tok in enumerate(rest):
        if tok == "dB" and idx:
            snr = _to_int(rest[idx - 1])
        elif tok == "WPM" and idx:
            wpm = _to_int(rest[idx - 1])
    spot_type = next((k for k in ("CQ", "NCDXF", "BEACON") if k in rest), "")
    return Spot(dxcall=call, freq_khz=freq, mode=mode, snr=snr, wpm=wpm,
                spot_type=spot_type, spotter=spotter, time_utc=hhmm + "Z",
                received=min(float(t), now))


# Phone (SSB) segments, kHz (IARU Region 1 band plan, contest practice).
SSB_SEGMENTS = (
    (1840, 2000), (3600, 3800), (7060, 7200), (14100, 14350),
    (18110, 18168), (21150, 21450), (24930, 24990), (28300, 29000), (50100, 50500),
)
_MODE_WORDS = {"SSB": "SSB", "USB": "SSB", "LSB": "SSB", "PH": "SSB", "PHONE": "SSB",
               "AM": "SSB", "FM": "SSB",
               "CW": "CW", "RTTY": "RTTY", "FT8": "FT8", "FT4": "FT4"}
# digital words in a comment (a spot "FT8 -12dB" / "PSK31 CQ"): not SSB
_DIGI_WORDS = {"FT8": "FT8", "FT4": "FT4", "JT65": "FT8", "JT9": "FT8", "PSK": "PSK",
               "PSK31": "PSK", "PSK63": "PSK", "DIGI": "FT8", "DATA": "FT8", "MSK144": "FT8",
               "Q65": "FT8", "JS8": "FT8", "RTTY": "RTTY"}
# FT8 / FT4 dial frequencies (kHz): their signals are 0 - 3 kHz above, on the
# radio's USB / data mode - e.g. 7074 - 7077 is FT8, though inside the 40 m
# SSB segment
DIGI_DIALS = {
    "FT8": (1840, 3573, 5357, 7074, 10136, 14074, 18100, 21074, 24915, 28074, 50313, 50323),
    "FT4": (3575.5, 7047.5, 10140, 14080, 18104, 21140, 24919, 28180, 50318),
}


def digital_mode(khz: float) -> str:
    """'FT8' / 'FT4' when the frequency is in an FT8 / FT4 window, else ''."""
    try:
        f = float(khz)
    except (TypeError, ValueError):
        return ""
    for mode, dials in DIGI_DIALS.items():
        if any(d <= f <= d + 3.0 for d in dials):
            return mode
    return ""


def digital_sure(khz: float) -> str:
    """FT8 / FT4 window outside the SSB segments (14074, 21074 ...): no doubt."""
    m = digital_mode(khz)
    return m if m and not is_phone_freq(khz) else ""


def digital_overlap(khz: float) -> str:
    """FT8 / FT4 window INSIDE the SSB segment on 40 m (7074 - 7077) and 160 m
    (1840 - 1843): SSB contesters work there too - shown as SSB unless PSK
    Reporter has the station on FT8 / FT4 there. (Other bands: not checked.)"""
    m = digital_mode(khz)
    try:
        f = float(khz)
    except (TypeError, ValueError):
        return ""
    on_40_160 = 7000 <= f <= 7300 or 1800 <= f <= 2000
    return m if m and on_40_160 and is_phone_freq(f) else ""


def _comment_mode(comment: str) -> str:
    for word in (comment or "").upper().replace(",", " ").split():
        if word in _DIGI_WORDS:
            return _DIGI_WORDS[word]
        if word in _MODE_WORDS:
            return _MODE_WORDS[word]
    return ""


_PHONE_CONTEST = re.compile(r"SSB|PHONE|(?:^|[^A-Z])PH(?:$|[^A-Z])")
_OTHER_MODES = re.compile(r"CW|RTTY|DIGI|FT8|FT4|MIX|PSK")


def is_phone_contest(name: str) -> bool:
    """N1MM contest name of an SSB-only contest (CQWWSSB, CQWPXSSB, ARRLDXSSB,
    NAQPSSB ...): no RBN needed. Mixed / CW / digital ones are not."""
    n = (name or "").upper()
    return bool(_PHONE_CONTEST.search(n)) and not _OTHER_MODES.search(n)


def is_phone_freq(khz: float) -> bool:
    return any(lo <= khz <= hi for lo, hi in SSB_SEGMENTS)


def guess_mode(freq_khz: float, comment: str = "") -> str:
    """Mode of a human cluster spot: a mode word in the comment, else an FT8 /
    FT4 window (7074 - 7077 ...), else the band plan (phone segment = SSB,
    below it = CW)."""
    m = _comment_mode(comment)
    if m:
        return m
    digi = digital_sure(freq_khz)      # 7074 - 7077 stays SSB (PSK Reporter may say FT8)
    if digi:
        return digi
    if is_phone_freq(freq_khz):
        return "SSB"
    return "CW"


def parse_cluster_spot(line: str) -> Spot | None:
    """A human DX-cluster spot, e.g.
    ``DX de S50ABC:   14205.0  K1ABC   59 tnx QSO   1200Z JN76``
    (no mode column - guessed from the comment / band plan)."""
    line = line.rstrip("\r\n")
    if not line.startswith("DX de"):
        return None
    head, _, rest = line[5:].partition(":")
    spotter = head.strip()
    tok = rest.split()
    if not spotter or len(tok) < 2:
        return None
    try:
        freq = float(tok[0])
    except ValueError:
        return None
    dxcall = tok[1]
    comment = tok[2:]
    time_utc = ""
    for idx in range(len(comment) - 1, -1, -1):
        w = comment[idx]
        if len(w) == 5 and w.endswith("Z") and w[:4].isdigit():
            time_utc = w
            comment = comment[:idx]
            break
    text = " ".join(comment)
    sp = Spot(dxcall=dxcall, freq_khz=freq, mode=guess_mode(freq, text), snr=None,
              wpm=None, spot_type="", spotter=spotter, time_utc=time_utc,
              received=time.time())
    sp.raw_line = line
    sp.mode_guessed = not _comment_mode(text)    # no mode word: from the band plan
    return sp


def unmarked_ft(spot, phone_contest: bool) -> str:
    """'FT8' / 'FT4' for a person's spot WITHOUT a mode word in the FT8 / FT4
    window of the 40 / 160 m SSB segment (7074 - 7077, 1840 - 1843) outside an
    SSB contest: in a CW or mixed contest those are FT8 stations - nobody runs
    SSB there (v0.7.211, S55OO). In an SSB contest it stays SSB, and PSK
    Reporter decides as before. '' = not such a spot."""
    if phone_contest or not getattr(spot, "mode_guessed", False):
        return ""
    if (spot.mode or "").upper() != "SSB" or (spot.spotter or "").endswith("-#"):
        return ""
    return digital_overlap(spot.freq_khz)


def spot_from_n1mm(pkt: dict, now: float | None = None) -> Spot:
    """A Spot from n1mm.parse_spot_packet: N1MM's mode (USB / LSB = SSB), else
    a mode word in the comment / the band plan; dB / WPM / CQ from a
    skimmer's comment ("CW 22 dB 28 WPM CQ")."""
    comment = pkt.get("comment", "")
    rest = comment.split()
    # N1MM's skimmer comments: "CW 22 dB 28 WPM CQ" or "CW 6DB Q:4* Z:14,22,24"
    m_snr = re.search(r"(-?\d+)\s*DB\b", comment, re.I)
    m_wpm = re.search(r"(\d+)\s*WPM\b", comment, re.I)
    snr = int(m_snr.group(1)) if m_snr else None
    wpm = int(m_wpm.group(1)) if m_wpm else None
    # the comment's own mode word first (N1MM often says USB for an FT8 spot),
    # then N1MM's mode - but USB / LSB in an FT8 / FT4 window is digital
    m = _comment_mode(pkt.get("comment", ""))
    if not m:
        m = _MODE_WORDS.get((pkt.get("mode") or "").upper(), "")
        if not m:
            m = _DIGI_WORDS.get((pkt.get("mode") or "").upper(), "")
        if m == "SSB" and digital_sure(pkt["freq_khz"]):
            m = digital_sure(pkt["freq_khz"])
    mode = m or guess_mode(pkt["freq_khz"], pkt.get("comment", ""))
    spot_type = next((k for k in ("CQ", "NCDXF", "BEACON") if k in rest), "")
    return Spot(dxcall=pkt["call"], freq_khz=float(pkt["freq_khz"]), mode=mode, snr=snr,
                wpm=wpm, spot_type=spot_type, spotter=pkt.get("spotter", ""),
                time_utc=time.strftime("%H%MZ", time.gmtime(time.time() if now is None else now)),
                received=time.time() if now is None else now, source="n1mm")


class SpottedFilter:
    """The Spotted filter: which SPOTTED stations (the DX) are kept, from
    every source - calls (prefix), DXCC (prefix or name), CQ zones,
    continents, or ww = all. Separate from the Spotters filter."""

    MODES = ("calls", "dxcc", "zones", "cont", "ww")

    def __init__(self, entity_of=None) -> None:
        self.entity_of = entity_of        # call -> cty Entity (name, continent, cq)
        self.mode = "ww"
        self.calls: tuple = ()
        self.dxcc: tuple = ()
        self.zones: frozenset = frozenset()
        self.conts: tuple = ()
        self._names: set | None = None

    def configure(self, mode: str, calls=(), dxcc=(), zones=(), conts=()) -> None:
        self.mode = mode if mode in self.MODES else "ww"
        self.calls = tuple(c.strip().upper() for c in calls if c.strip())
        self.dxcc = tuple(d.strip() for d in dxcc if d.strip())
        self.zones = frozenset(int(z) for z in zones)
        self.conts = tuple(c.strip().upper() for c in conts if c.strip())
        self._names = None

    def active(self) -> bool:
        return self.mode != "ww" and bool({"calls": self.calls, "dxcc": self.dxcc,
                                           "zones": self.zones, "cont": self.conts}[self.mode])

    def label(self) -> str:
        if not self.active():
            return "all"
        if self.mode == "calls":
            return ", ".join(self.calls)
        if self.mode == "dxcc":
            return "DXCC " + ", ".join(self.dxcc)
        if self.mode == "zones":
            return "zone " + ", ".join(str(z) for z in sorted(self.zones))
        return "continent " + ", ".join(self.conts)

    def _ent(self, call: str):
        if self.entity_of is None:
            return None
        try:
            return self.entity_of(call)
        except Exception:  # noqa: BLE001
            return None

    def accept(self, dxcall: str) -> bool:
        if not self.active():
            return True
        call = (dxcall or "").strip().upper()
        if self.mode == "calls":
            return any(call.startswith(c) for c in self.calls)
        ent = self._ent(call)
        if ent is None:
            return False                   # unknown country: not in the filter
        if self.mode == "dxcc":
            if self._names is None:
                names = set()
                for item in self.dxcc:
                    e = self._ent(item.upper())
                    names.add(e.name.lower() if e is not None else item.lower())
                if self.entity_of is None:
                    return False
                self._names = names
            return ent.name.lower() in self._names
        if self.mode == "zones":
            return getattr(ent, "cq", None) in self.zones
        return getattr(ent, "continent", None) in self.conts


class PeopleFilter:
    """People's spots through the one spotter filter (``SpotterFilter.people_accept``)."""

    primary = ""

    def __init__(self, spotter_filter) -> None:
        self.sf = spotter_filter

    def accept(self, spotter: str) -> bool:
        return self.sf.people_accept(spotter)


class ContinentFilter:
    """Human cluster spots: keep spotters on our continent (or all)."""

    def __init__(self, continent_of=None, home_cont=None, wanted: str = "EU") -> None:
        self.continent_of = continent_of
        self.home_cont = home_cont or (lambda: "EU")
        self.wanted = (wanted or "").strip().upper()
        self.primary = ""

    def accept(self, spotter: str) -> bool:
        if self.wanted in ("", "ALL", "*"):
            return True
        if self.continent_of is None:
            return True
        base = (spotter or "").upper().split("-")[0]
        want = self.home_cont() if self.wanted in ("HOME", "OWN") else self.wanted
        return self.continent_of(base) == want


_ZONE_RE = re.compile(r"^(?:NEAR)?(?:ZONE|CQZ|CQZONE)(\d{1,2})$")


def parse_spotters(text: str) -> tuple[tuple[str, ...], frozenset[int]]:
    """``"TK0C, IT9ABC, ZONE14, ZONE15"`` -> (call prefixes, CQ zones).
    A zone entry (ZONE14, CQZ14, NEARZONE14) = every skimmer in that zone."""
    calls, zones = [], set()
    for tok in (text or "").upper().replace(";", ",").replace(" ", ",").split(","):
        tok = tok.strip()
        if not tok:
            continue
        m = _ZONE_RE.match(tok)
        if m and 1 <= int(m.group(1)) <= 40:
            zones.add(int(m.group(1)))
        elif tok not in calls:
            calls.append(tok)
    return tuple(calls), frozenset(zones)


class SpotterFilter:
    """Which skimmers' spots to keep: the chosen ones - ``primary`` is a list
    ("TK0C, IT9ABC, ZONE15": call prefixes and whole CQ zones, all used
    together) - and, while every one of them has been quiet for ``quiet_s``
    (offline?), backup skimmers: the listed ``backups`` (call prefixes) or,
    if none are listed, every skimmer on our own continent. Switches back as
    soon as a chosen one spots again. At start the backups come after
    ``start_s`` already if no chosen one has spotted yet (an offline own
    skimmer shouldn't mean 5 minutes of an empty list)."""

    def __init__(self, primary: str, backups=(), continent_of=None, home_cont=None,
                 quiet_s: float = 300, clock=time.time, zone_of=None,
                 start_s: float = 90) -> None:
        self.calls, self.zones = parse_spotters(primary)
        # the first call: SH/DX spotter= at start (one skimmer only), the label
        self.primary = self.calls[0] if self.calls else ""
        self.multi = len(self.calls) + len(self.zones) > 1
        self.backups = tuple(b.strip().upper() for b in backups if b.strip())
        self.continent_of = continent_of
        self.zone_of = zone_of           # call -> CQ zone (cty) or None
        self.home_cont = home_cont or (lambda: "EU")
        self.quiet_s = quiet_s
        self.clock = clock
        self.last_primary = clock()  # start: give the chosen ones time to speak ...
        self.start_s = min(start_s, quiet_s)   # ... but not 5 minutes
        self.heard_primary = False
        self._zcache: dict[str, int | None] = {}
        self.mode = ""                   # "" = from ``primary`` (calls + zones together)
        self.dxcc: tuple[str, ...] = ()
        self.conts: tuple[str, ...] = ()
        self.entity_of = None            # call -> cty Entity (DXCC filter)
        self._dxcc_names: set | None = None

    # ---- the one filter for every source (the Spotters buttons) ---------------------
    MODES = ("calls", "dxcc", "zones", "cont", "ww")

    def configure(self, mode: str, calls=(), dxcc=(), zones=(), conts=()) -> None:
        """calls: skimmer / spotter call prefixes; dxcc: countries (prefix or
        name: S5, 9A, Slovenia); zones: CQ zones; cont: continents; ww: all."""
        mode = mode if mode in self.MODES else "calls"
        self.mode = mode
        self.calls = tuple(c.upper() for c in calls) if mode == "calls" else ()
        self.zones = frozenset(int(z) for z in zones) if mode == "zones" else frozenset()
        self.dxcc = tuple(d.strip() for d in dxcc if d.strip()) if mode == "dxcc" else ()
        self.conts = tuple(c.upper() for c in conts) if mode == "cont" else ()
        self._dxcc_names = None
        self.primary = self.calls[0] if self.calls else ""
        self.multi = not (mode == "calls" and len(self.calls) == 1)
        self.last_primary = self.clock()
        self.heard_primary = False

    def label(self) -> str:
        if self.mode == "ww":
            return "worldwide (all)"
        if self.mode == "dxcc":
            return "DXCC " + ", ".join(self.dxcc)
        if self.mode == "cont":
            return "continent " + ", ".join(self.conts)
        return ", ".join(list(self.calls) + [f"zone {z}" for z in sorted(self.zones)])

    def active(self) -> bool:
        return bool(self.calls or self.zones or self.dxcc or self.conts)

    def _names(self) -> set:
        """The DXCC list as cty country names (S5 -> Slovenia)."""
        if self._dxcc_names is None:
            names = set()
            for item in self.dxcc:
                ent = None
                if self.entity_of is not None:
                    try:
                        ent = self.entity_of(item.upper())
                    except Exception:  # noqa: BLE001
                        ent = None
                names.add(ent.name.lower() if ent is not None else item.lower())
            if self.entity_of is None:
                return names             # cty not there yet: try again next time
            self._dxcc_names = names
        return self._dxcc_names

    def _area(self, base: str) -> bool:
        """DXCC / continent of a spotter (zones: ``_zone``)."""
        if self.dxcc:
            ent = None
            if self.entity_of is not None:
                try:
                    ent = self.entity_of(base)
                except Exception:  # noqa: BLE001
                    ent = None
            return ent is not None and ent.name.lower() in self._names()
        if self.conts:
            return self.continent_of is not None and self.continent_of(base) in self.conts
        return False

    def matches(self, spotter: str) -> bool:
        """``accept`` without its side effects (the traffic console asks it):
        a chosen skimmer, or - while the chosen ones are quiet - a backup."""
        sp = (spotter or "").upper()
        if not self.active():
            return True
        if self.chosen(sp):
            return True
        if not self.backup_active():
            return False
        if self.backups:
            return any(sp.startswith(b) for b in self.backups)
        if self.continent_of is None:
            return False
        return self.continent_of(sp.split("-")[0]) == self.home_cont()

    def people_accept(self, spotter: str) -> bool:
        """A person's cluster spot (Cluster, HamQTH): the same filter - with
        Calls (skimmers, no person is S53WW) their continent."""
        if not self.active():
            return True
        base = (spotter or "").upper().split("-")[0]
        if self.calls and not (self.zones or self.dxcc or self.conts):
            if self.continent_of is None:
                return True
            want = {self.continent_of(c.split("-")[0]) for c in self.calls} - {None}
            return self.continent_of(base) in (want or {self.home_cont()})
        if self.zones:
            return self._zone(base) in self.zones
        return self._area(base)

    backup_off = False      # Settings > Spots > Disable backup spots (v0.7.206)

    def backup_active(self) -> bool:
        if self.backup_off:
            return False                 # only the chosen skimmers, always
        wait = self.quiet_s if self.heard_primary else self.start_s
        return self.active() and self.clock() - self.last_primary > wait

    def _zone(self, base: str) -> int | None:
        if self.zone_of is None:
            return None
        if base not in self._zcache:
            if len(self._zcache) > 5000:
                self._zcache.clear()
            try:
                z = self.zone_of(base)
            except Exception:  # noqa: BLE001
                z = None
            self._zcache[base] = int(z) if z else None
        return self._zcache[base]

    def chosen(self, spotter: str) -> bool:
        """One of the chosen skimmers (a listed call, or in a listed zone)."""
        sp = (spotter or "").upper()
        if any(sp.startswith(c) for c in self.calls):
            return True
        if self.dxcc or self.conts:
            return self._area(sp.split("-")[0])
        return bool(self.zones) and self._zone(sp.split("-")[0]) in self.zones

    def accept(self, spotter: str) -> bool:
        sp = (spotter or "").upper()
        if not self.active():
            return True
        if self.chosen(sp):
            self.last_primary = self.clock()
            self.heard_primary = True
            return True
        if not self.backup_active():
            return False
        if self.backups:
            return any(sp.startswith(b) for b in self.backups)
        if self.continent_of is None:
            return False
        base = sp.split("-")[0]
        return self.continent_of(base) == self.home_cont()


class _BackToPrimary(Exception):
    """Backup has run long enough: try RBN's own telnet again."""


KEEPALIVE_IDLE_MS = 60000      # TCP keepalive: first probe after a minute of quiet
KEEPALIVE_INTERVAL_MS = 10000  # ... then every 10 s; Windows gives up after 10 = ~3 min


def enable_keepalive(sock) -> bool:
    """TCP keepalive on a telnet socket, so the OS notices a dead peer (a
    router that forgot the connection, a frozen node) even when the feed is
    quiet - the read then fails and the client reconnects (v0.7.241).
    Never fails the connection itself."""
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        if hasattr(socket, "SIO_KEEPALIVE_VALS"):          # Windows
            sock.ioctl(socket.SIO_KEEPALIVE_VALS,
                       (1, KEEPALIVE_IDLE_MS, KEEPALIVE_INTERVAL_MS))
        else:                                              # Linux / macOS
            idle = getattr(socket, "TCP_KEEPIDLE", None) or getattr(socket, "TCP_KEEPALIVE", None)
            if idle is not None:
                sock.setsockopt(socket.IPPROTO_TCP, idle, KEEPALIVE_IDLE_MS // 1000)
            if hasattr(socket, "TCP_KEEPINTVL"):
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL,
                                KEEPALIVE_INTERVAL_MS // 1000)
            if hasattr(socket, "TCP_KEEPCNT"):
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 10)
        return True
    except (OSError, ValueError, AttributeError):
        return False


class RBNClient(threading.Thread):
    """Connects to the RBN telnet feed and pushes matching spots to a queue."""

    def __init__(
        self,
        host: str,
        port: int,
        callsign: str,
        spotter_filter: str,
        out_queue: "queue.Queue[Spot]",
        on_status=None,
        history: int = 30,
        backup: tuple[str, int] | None = None,
        backup_commands: Iterable[str] = (),
        silent_s: float = 120,
        retry_primary_s: float = 600,
        kind: str = "rbn",
        modes: Iterable[str] = (),
        name: str = "rbn",
        on_raw=None,
    ) -> None:
        super().__init__(daemon=True, name="rbn")
        # every live spot before the skimmer filter (band-open counter)
        self.on_raw = on_raw
        self.on_reset = None
        # Backup telnet server (a DX cluster passing on the RBN skimmer
        # spots, e.g. azure.s53m.com:8000): used when RBN's own telnet
        # fails twice in a row or sends nothing for ``silent_s``; after
        # ``retry_primary_s`` RBN is tried again.
        self.backup = backup if backup and backup[0] else None
        self.backup_commands = tuple(c for c in backup_commands if c.strip())
        self._wake = threading.Event()   # kick(): reconnect now, not after the backoff
        self._errs = 0                   # connection errors in a row (logged quietly)
        self.silent_s = silent_s
        self.retry_primary_s = retry_primary_s
        self.on_backup = False
        # the preferred server: RBN (False) or the telnet backup (True) - the
        # window's "Spots: RBN | Telnet" button; the other one stays the fallback
        self.prefer_backup = False
        self._switch_now = False
        self._last_dx = time.monotonic()
        # nothing at all received this long on an open connection = it hung
        # (NAT forgot it, the node froze): drop it and reconnect; 0 = off
        # ([rbn] telnet_silent_minutes, v0.7.241)
        self.rx_silent_s = 0.0
        self._last_rx = time.monotonic()
        self._login_at = 0.0
        # "cluster": human DX-cluster spots (SSB); only ``modes`` are kept
        self.kind = kind
        self.modes = {m.upper() for m in modes}
        self.name = name
        # after login ask for the last spots (SH/DX), so the list isn't empty
        self.history = max(0, int(history or 0))
        self.host = host
        self.port = port
        self.callsign = callsign
        # a prefix string (S53WW) or a SpotterFilter (with backup skimmers)
        self.spotter_filter = (
            spotter_filter if hasattr(spotter_filter, "accept")
            else (spotter_filter or "").upper()
        )
        self.queue = out_queue
        self.on_status = on_status
        self._stop = threading.Event()
        self._sock: socket.socket | None = None
        self._cur_target: tuple[str, int] | None = None
        # a connection with the SAME login to the same node is open already
        # (N1MM's telnet through POUNCer's relay): (host, port, call) - don't
        # open a second one (the node would throw one of the two out); the
        # relay's lines come in through feed_shared()
        self.shared: tuple[str, int, str] | None = None
        self.hold = False            # standby: the CW spots come from the HTTP feed
        # what this connection passes on: skimmer spots ('DX de S53WW-#: ...
        # dB ... WPM') and/or - a filter object with accept(spotter) - the
        # cluster's spots of people (one login for both on a DX cluster)
        self.skimmers = True
        self.people = None
        self.on_line = None          # (line) - its lines that aren't spots (answers, announcements)
        self._logged_in = False
        self._feed_epoch = str(time.monotonic_ns())

    # ---- one connection for N1MM and POUNCer ---------------------------------------
    def _server(self) -> tuple[str, int]:
        return tuple(self.backup) if self.on_backup and self.backup else (self.host, self.port)

    def _is_shared(self, target: tuple[str, int] | None = None) -> bool:
        sh = self.shared
        if not sh or not self.callsign:
            return False
        host, port = target or self._server()
        return (str(host).lower() == str(sh[0]).lower() and int(port) == int(sh[1])
                and self.callsign.upper() == str(sh[2]).upper())

    def share(self, host: str | None, port: int = 0, call: str = "") -> None:
        """The relay has (host, port) open as ``call`` (None = not any more).
        Same node and login as ours: close ours and read the relay's lines;
        when it goes, connect ourselves again."""
        self.shared = (host, int(port), call) if host else None
        if self._is_shared(self._cur_target) if self._cur_target else False:
            sock = self._sock
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        self._wake.set()

    def set_hold(self, on: bool) -> None:
        """Standby (no connection) while another feed delivers - 'Spots:
        HTTP'; False = connect again (the fallback)."""
        on = bool(on)
        if on == self.hold:
            return
        self.hold = on
        if on and self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        self._wake.set()

    def connected(self) -> bool:
        return self._sock is not None and self._logged_in

    def send_line(self, line: str) -> bool:
        """Send a line to the node over this connection (a port 10000
        client's command); False = not connected."""
        sock = self._sock
        if sock is None or not self._logged_in:
            return False
        try:
            if re.match(r"^(?:sh(?:ow)?)[ /]+dx(?:\s|$|/)", line.strip(), re.I):
                self._history_deadline = time.monotonic() + 5
                self._history_remaining = 200
            sock.sendall((line.strip() + "\r\n").encode("ascii", "replace"))
            traffic.emit(f"{self._traffic_name()} >", line.strip())
            return True
        except OSError:
            return False

    def feed_shared(self, line: str) -> None:
        """A line from the relay's connection: used as our own while shared."""
        if self._is_shared():
            self._last_dx = time.monotonic()
            self._consume(line.rstrip("\r\n") + "\n", "")

    def _traffic_name(self) -> str:
        """The traffic console's source: 'telnet' while the CW feed comes from
        the telnet server (backup_host), else the connection's own name."""
        if self.kind == "rbn" and self.on_backup and self.backup:
            return "telnet"
        return self.name or self.kind

    def prefer(self, backup: bool) -> None:
        """Use RBN (False) or the telnet backup (True) from now on - switches
        at once (the connection is closed and the other one opened); if it
        fails, the other one is used meanwhile, as before."""
        backup = bool(backup) and self.backup is not None
        if backup == self.prefer_backup and backup == self.on_backup:
            return
        self.prefer_backup = backup
        self.on_backup = backup
        if self.is_alive():
            self._switch_now = True
            sock = getattr(self, "_sock", None)
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
            self._wake.set()

    def kick(self) -> None:
        """The internet is back: try again now instead of after the backoff."""
        self._wake.set()

    def _pause(self, seconds: float) -> None:
        self._wake.wait(seconds)
        self._wake.clear()

    def _close_sock(self) -> None:
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        sock = self._sock
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass

    def _status(self, text: str) -> None:
        self.status_text = text              # (hover over its Spots button)
        if self.on_status is not None:
            try:
                self.on_status(text)
            except Exception:
                log.exception("RBN status callback failed")

    def run(self) -> None:
        backoff = 2
        fails = 0               # RBN failures in a row
        while not self._stop.is_set():
            back_to_rbn = False
            if self.hold:
                self._status("standby - the HTTP feed delivers")
                while self.hold and not self._stop.is_set():
                    self._pause(1)
                backoff, fails = 2, 0
                continue
            if self._is_shared():
                tgt = self._server()
                self._status(f"via N1MM's connection to {tgt[0]}:{tgt[1]} (one login)")
                while self._is_shared() and not self._stop.is_set() and not self._switch_now:
                    self._pause(1)
                self._switch_now = False
                backoff, fails = 2, 0
                continue
            try:
                if self.on_backup:
                    self._connect_and_read(*self.backup, backup=True)
                else:
                    self._connect_and_read(self.host, self.port)
                backoff = 2
            except _BackToPrimary:
                back_to_rbn = True
            except Exception as exc:  # noqa: BLE001 - keep the thread alive
                if (not self._stop.is_set() and not self._switch_now and not self._is_shared()
                        and not self.hold):
                    self._errs += 1
                    # the 1st, then every 10th: an outage doesn't fill the log
                    if self._errs == 1 or self._errs % 10 == 0:
                        log.warning("%s connection error (%s:%s%s): %s%s", self.name or self.kind,
                                    *(self.backup if self.on_backup else (self.host, self.port)),
                                    ", backup" if self.on_backup else "", exc,
                                    f" ({self._errs} in a row)" if self._errs > 1 else "")
            self._close_sock()            # a failed / hung connection: really closed now
            if self.on_reset is not None:
                self.on_reset(self._feed_id(), self._feed_epoch)
            if self._stop.is_set():
                break
            if self._is_shared() or self.hold:   # closed for the relay / HTTP: wait at the top
                continue
            if self._switch_now:              # the button: the other server, now
                self._switch_now = False
                self._wake.clear()
                fails, backoff = 0, 2
                self._status("switching to " + (f"{self.backup[0]}:{self.backup[1]}"
                                                if self.on_backup else f"{self.host}:{self.port}"))
                continue
            if self.on_backup != self.prefer_backup:
                # on the fallback: time to try the preferred one again, or it failed too
                self.on_backup = self.prefer_backup
                fails = 0
                self._status("trying " + ("the telnet backup" if self.prefer_backup else "RBN")
                             + " again")
                self._pause(1)
                continue
            fails += 1
            if self.backup and fails >= 2:
                self.on_backup = not self.prefer_backup
                if self.on_backup:
                    self._status(f"RBN down - switching to backup {self.backup[0]}:{self.backup[1]}")
                else:
                    self._status(f"backup {self.backup[0]} down - using RBN meanwhile")
                self._pause(1)
                continue
            self._status("disconnected, reconnecting")
            if self._wake.is_set():
                backoff = 2                # kicked: the internet is back
            self._pause(backoff)
            backoff = min(backoff * 2, 60)

    def _connect_and_read(self, host: str | None = None, port: int | None = None,
                          backup: bool = False) -> None:
        self._feed_epoch = str(time.monotonic_ns())
        host, port = host or self.host, port or self.port
        self._status(f"connecting to {host}:{port}" + (" (backup)" if backup else ""))
        sock = socket.create_connection((host, port), timeout=30)
        self._cur_target = (host, port)
        if self._is_shared((host, port)) or self.hold:   # relay / HTTP took it meanwhile
            sock.close()
            return
        if self._errs:
            log.info("%s connected again (%s:%s) after %d failed tries", self.name or self.kind,
                     host, port, self._errs)
            self._errs = 0
        sock.settimeout(1.0)   # wake up every second (login / SH/DX timing)
        enable_keepalive(sock)
        self._sock = sock
        self._last_rx = time.monotonic()
        telnet = TelnetFilter()
        buf = ""
        logged_in = False
        login_deadline = time.monotonic() + 3.0
        self._history_lines = 0
        self._logged_in = False
        hist_at = None          # when to ask for the last spots
        hist_step = 0           # 0: filtered on our skimmer, 1: plain, 2: done
        started = time.monotonic()
        self._last_dx = started
        cmds_sent = not (backup or self.kind == "cluster")
        while not self._stop.is_set():
            if self.hold or self._is_shared((host, port)):
                sock.close()                    # standby / the relay's login now
                return
            now = time.monotonic()
            if backup != self.prefer_backup and now - started > self.retry_primary_s:
                raise _BackToPrimary()          # on the fallback long enough: try the preferred
            if not backup and not self.prefer_backup and self.backup and logged_in and \
                    now - self._last_dx > self.silent_s:
                raise ConnectionError(f"RBN sent no spots for {int(self.silent_s)} s")
            if logged_in and not cmds_sent and now > self._login_at + 1:
                for cmd in self.backup_commands:     # e.g. set/skimmer
                    try:
                        sock.sendall((cmd.strip() + "\r\n").encode("ascii", "ignore"))
                        traffic.emit(f"{self._traffic_name()} >", cmd.strip())
                    except OSError:
                        pass
                if self.backup_commands:
                    self._reply_lines = 4     # log what the node says to them
                cmds_sent = True
            if logged_in and self.history and hist_step < 2:
                now = time.monotonic()
                if hist_at is None:
                    hist_at = now + 2.0
                elif now >= hist_at:
                    if hist_step == 0 or not self._history_lines:
                        self._ask_history(sock, filtered=(hist_step == 0))
                    hist_step += 1
                    hist_at = now + 5.0   # no answer to the filtered one: plain
            try:
                chunk = sock.recv(4096)
            except socket.timeout:
                if not logged_in and time.monotonic() > login_deadline:
                    self._send_login(sock)
                    logged_in = True
                silent = self.rx_silent_s
                if silent and time.monotonic() - self._last_rx > silent:
                    took = f"{silent / 60:.0f} min" if silent >= 60 else f"{silent:.0f} s"
                    raise ConnectionError(f"nothing received for {took} - "
                                          "the connection hung, reconnecting")
                continue
            if not chunk:
                raise ConnectionError("the server closed the connection")
            self._last_rx = time.monotonic()
            data, reply = telnet.feed(chunk)
            if reply:
                try:
                    sock.sendall(reply)
                except OSError:
                    pass
            if data:
                buf = self._consume(data.decode("latin-1"), buf)
                if not logged_in and "call" in buf.lower():
                    self._send_login(sock)
                    logged_in = True
            if not logged_in and time.monotonic() > login_deadline:
                self._send_login(sock)
                logged_in = True

    def _feed_id(self):
        name = self.name or self.kind or "rbn"
        return f"rbn:{self.port}" if name == "rbn" else name

    def _tag_spot(self, spot):
        spot.feed_id = self._feed_id()
        if (time.monotonic() < getattr(self, "_history_deadline", 0)
                and getattr(self, "_history_remaining", 0) > 0):
            spot.history = True
            self._history_remaining -= 1
        spot.feed_epoch = getattr(self, "_feed_epoch", "")
        return spot

    def _consume(self, text: str, buf: str) -> str:
        buf += text
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            if traffic._sink is not None:            # console open: show the raw line
                traffic.emit(self._traffic_name(), line.rstrip("\r"))
            at = line.find("DX de ")
            if at > 0:            # a prompt without a newline in front of it
                line = line[at:]
            if line.startswith("DX de"):
                self._last_dx = time.monotonic()   # the feed is alive
            elif self.on_line is not None and line.strip():
                try:
                    self.on_line(line.rstrip("\r"))   # answers / announcements -> port 10000
                except Exception:  # noqa: BLE001
                    pass
            elif getattr(self, "_reply_lines", 0) > 0 and line.strip():
                self._reply_lines -= 1      # e.g. the node's answer to accept/spots
                log.info("%s: node says: %s", self.name or self.kind, line.strip()[:120])
            if self.kind == "cluster":
                spot = parse_cluster_spot(line)
                if spot is not None and not self.skimmers and spot.spotter.endswith("-#"):
                    continue                     # people only: skimmers come from RBN / Telnet / HTTP
            else:
                spot = parse_spot(line)
                person = line.startswith("DX de") and not (
                    spot is not None and spot.spotter.endswith("-#"))
                if person and self.people is not None:
                    self._person_spot(line)          # a person's spot (no '-#')
                    continue
                if person:
                    # Cluster off: POUNCer takes no people's spots - not into
                    # the list, not to port 10000 (v0.7.211; before, one with
                    # a mode word, or a time read as the mode, slipped through)
                    if self.on_raw is not None:
                        ppl = parse_cluster_spot(line)
                        if ppl is not None:
                            try:
                                self.on_raw(self._tag_spot(ppl))
                            except Exception:  # noqa: BLE001
                                pass
                    continue
                if spot is not None and not self.skimmers:
                    if self.on_raw is not None:
                        try:
                            self.on_raw(self._tag_spot(spot))
                        except Exception:  # noqa: BLE001
                            pass
                    continue
            if spot is not None and self.on_raw is not None:
                try:
                    self.on_raw(self._tag_spot(spot))
                except Exception:  # noqa: BLE001 - never stop the feed
                    pass
            if spot is not None and spot.collector_routed:
                continue  # UI evidence intake applies admission after learning
            if spot is None:
                spot = parse_history(line)
                if spot is None:
                    continue
                spot.history = True
                self._tag_spot(spot)
                self._history_lines += 1
                if self.kind == "cluster":
                    spot.mode = guess_mode(spot.freq_khz, spot.mode)
            if self.modes and spot.mode.upper() not in self.modes:
                if spot.mode.upper() in traffic.DIGITAL:
                    traffic.digi_out(self._traffic_name(), spot,
                                     f"dropped: mode {spot.mode} not in Spots modes "
                                     f"{','.join(sorted(self.modes))}")
                continue
            if hasattr(self.spotter_filter, "accept"):
                if not self.spotter_filter.accept(spot.spotter):
                    continue
            elif self.spotter_filter and not spot.spotter.upper().startswith(self.spotter_filter):
                continue
            try:
                self.queue.put_nowait(spot)
            except queue.Full:
                pass
        return buf

    def _person_spot(self, line: str) -> None:
        """A DX cluster spot of a person (no '-#' skimmer): its own filter
        (spotter continent), the mode from the comment / band plan."""
        spot = parse_cluster_spot(line)
        if spot is None or spot.spotter.endswith("-#"):
            return
        spot.source = "cluster"
        if self.on_raw is not None:
            try:
                self.on_raw(self._tag_spot(spot))
            except Exception:  # noqa: BLE001
                pass
        if spot.collector_routed:
            return
        if not self.people.accept(spot.spotter):
            return
        try:
            self.queue.put_nowait(spot)
        except queue.Full:
            pass

    def _primary(self) -> str:
        """The skimmer for SH/DX spotter= - none (plain SH/DX, filtered here)
        when several skimmers / zones are chosen."""
        f = self.spotter_filter
        if getattr(f, "multi", False):
            return ""
        return (getattr(f, "primary", f) or "").upper()

    def _ask_history(self, sock: socket.socket, filtered: bool) -> None:
        """SH/DX: the last spots - first only our skimmer's (AR-Cluster
        ``spotter=``), then, if that gave nothing, the plain last N."""
        primary = self._primary()
        if filtered and primary:
            spotter = primary if "-" in primary else primary + "-#"
            cmd = f"sh/dx/{max(self.history, 100)} spotter={spotter}"
        else:
            cmd = f"sh/dx/{self.history}"
        try:
            self._history_deadline = time.monotonic() + 5
            self._history_remaining = 200
            sock.sendall((cmd + "\r\n").encode("ascii", "ignore"))
            traffic.emit(f"{self._traffic_name()} >", cmd)
            log.info("RBN: %s", cmd)
        except OSError as exc:
            log.warning("RBN %s failed: %s", cmd, exc)

    def _send_login(self, sock: socket.socket) -> None:
        self._login_at = time.monotonic()
        self._logged_in = True
        if not self.callsign:
            self._status("no callsign: set [rbn] callsign in config.ini")
            return
        try:
            sock.sendall((self.callsign + "\r\n").encode("ascii", "ignore"))
            traffic.emit(f"{self._traffic_name()} >", self.callsign)
            self._status(f"logged in as {self.callsign}" +
                         (f" (backup {self.backup[0]})" if self.on_backup and self.backup else ""))
        except OSError as exc:
            log.warning("failed to send RBN login: %s", exc)


class OnFreqTracker:
    """How long each station has been calling on one frequency (from RBN).

    Same call and band, re-spotted within ``stay_khz`` of where it was and
    within ``gap_s`` of the last spot = still there; otherwise it moved or
    came back = a new start.
    """

    def __init__(self, stay_khz: float = 0.5, gap_s: float = 600) -> None:
        self.stay_khz = stay_khz
        self.gap_s = gap_s
        # (call, band) -> [freq kHz, first heard there, last heard there]
        self._d: dict[tuple[str, str], list[float]] = {}

    def add(self, spot: "Spot", band: str | None) -> None:
        if not band or is_beacon(spot):
            return
        key = (spot.dxcall.upper(), band)
        now = spot.received
        e = self._d.get(key)
        if e and abs(e[0] - spot.freq_khz) <= self.stay_khz and now - e[2] <= self.gap_s:
            e[0], e[2] = spot.freq_khz, now
        else:
            self._d[key] = [spot.freq_khz, now, now]

    def minutes(self, call: str, band: str | None, freq_khz: float, now: float) -> int | None:
        """Minutes on this frequency (None: not tracked / it moved away)."""
        e = self._d.get((call.upper(), band))
        if not e or abs(e[0] - freq_khz) > self.stay_khz:
            return None
        return int((now - e[1]) // 60)

    def first_heard(self, call: str, band: str | None, freq_khz: float) -> float | None:
        """When it was first heard on this frequency (epoch), None if not tracked."""
        e = self._d.get((call.upper(), band))
        if not e or abs(e[0] - freq_khz) > self.stay_khz:
            return None
        return e[1]

    def prune(self, cutoff: float) -> None:
        for key in [k for k, e in self._d.items() if e[2] < cutoff]:
            del self._d[key]

