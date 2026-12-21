"""PSK Reporter check: one call watched, FT8 near the spot = not SSB."""

import json
import queue
import socket
import struct
import threading
import time
import types
import unittest

from pouncer import pskr
from pouncer.rbn import Spot, digital_overlap, digital_sure, guess_mode


def publish(topic: str, payload: dict) -> bytes:
    body = pskr._str(topic) + json.dumps(payload).encode()
    return bytes([0x30]) + pskr._varint(len(body)) + body


class FakeBroker:
    """Answers CONNECT / SUBSCRIBE and sends a report of the subscribed call."""

    def __init__(self, report_khz: float, mode: str = "FT8") -> None:
        self.a, self.b = socket.socketpair()
        self.topics = []
        self.report_khz, self.mode = report_khz, mode
        threading.Thread(target=self.run, daemon=True).start()

    def run(self) -> None:
        f = self.b
        try:
            while True:
                first = f.recv(1)
                if not first:
                    return
                n, mult = 0, 1
                while True:
                    b = f.recv(1)[0]
                    n += (b & 0x7F) * mult
                    mult *= 128
                    if not b & 0x80:
                        break
                body = f.recv(n) if n else b""
                kind = first[0] >> 4
                if kind == 1:
                    f.sendall(b"\x20\x02\x00\x00")
                elif kind == 8:
                    pid = body[:2]
                    tl = struct.unpack("!H", body[2:4])[0]
                    topic = body[4:4 + tl].decode()
                    self.topics.append(topic)
                    f.sendall(b"\x90\x03" + pid + b"\x00")
                    call = topic.split("/")[5]
                    f.sendall(publish(f"pskr/filter/v2/40m/{self.mode}/{call}/X/JN76/JO/1/2",
                                      {"sc": call, "f": int(self.report_khz * 1000),
                                       "md": self.mode, "rp": -10, "rc": "DL1X"}))
                elif kind == 14:
                    return
        except OSError:
            return


class PacketTests(unittest.TestCase):
    def test_topic_and_packets(self) -> None:
        self.assertEqual(pskr.topic_for("k1abc"), "pskr/filter/v2/+/+/K1ABC/#")
        self.assertIsNone(pskr.topic_for("EA8/S55OO"))
        self.assertEqual(pskr._varint(321), bytes([0xC1, 0x02]))
        self.assertTrue(pskr.connect_packet("x").startswith(b"\x10"))
        self.assertEqual(pskr.subscribe_packet(1, "a")[0], 0x82)

    def test_windows(self) -> None:
        self.assertEqual(digital_overlap(7076.0), "FT8")     # inside the 40 m SSB segment
        self.assertEqual(digital_overlap(1841.0), "FT8")     # 160 m
        self.assertEqual(digital_overlap(50314.0), "")       # 6 m: not checked
        self.assertEqual(digital_sure(7076.0), "")
        self.assertEqual(digital_sure(14075.0), "FT8")       # below 20 m SSB: sure
        self.assertEqual(guess_mode(7076.0, "59"), "SSB")    # unclear: SSB first
        self.assertEqual(guess_mode(14075.0, "cq"), "FT8")


class CheckerTests(unittest.TestCase):
    def test_ft8_report_near_the_spot(self) -> None:
        broker = FakeBroker(7075.8)
        c = pskr.PskChecker(connector=lambda: broker.a, watch_s=60)
        c.ask("K1ABC", 7076.0)
        for _ in range(50):
            if c.digital("K1ABC", 7076.0):
                break
            time.sleep(0.05)
        self.assertEqual(c.digital("K1ABC", 7076.0), "FT8")
        self.assertEqual(c.digital("K1ABC", 7150.0), "")     # far from it: not him there
        self.assertEqual(broker.topics, ["pskr/filter/v2/+/+/K1ABC/#"])
        self.assertNotIn("K1ABC", c._want)                   # confirmed: no longer watched
        for _ in range(60):                                  # ... and the line is hung up
            if c._thread is None or not c._thread.is_alive():
                break
            time.sleep(0.05)
        self.assertFalse(c._thread.is_alive())
        c.stop()

    def test_answer_times_are_kept(self) -> None:
        """v0.7.210: how long PSK Reporter took - kept and summed up for the log."""
        now = [1000.0]
        c = pskr.PskChecker(clock=lambda: now[0], connector=lambda: (_ for _ in ()).throw(OSError("x")))
        self.assertEqual(c.timing_line(), "")
        c._asked["K1ABC"] = 1000.0
        c._near["K1ABC"] = [7074.5]
        c._want["K1ABC"] = 1120.0
        now[0] = 1040.0
        c.add_report({"call": "K1ABC", "khz": 7075.0, "mode": "FT8", "t": now[0]})
        self.assertEqual(c.timings, [40.0])
        self.assertNotIn("K1ABC", c._asked)
        c.no_answer = 2
        line = c.timing_line()
        self.assertIn("1 answers, median 40 s", line)
        self.assertIn("2 without one", line)

    def test_no_connection_confirms_nothing(self) -> None:
        def fail():
            raise OSError("down")
        c = pskr.PskChecker(connector=fail)
        c.ask("K1ABC")
        time.sleep(0.2)
        self.assertEqual(c.digital("K1ABC", 7076.0), "")


class AppTests(unittest.TestCase):
    def _fake(self, contest=""):
        from tests.test_so2r import _import_app
        P = _import_app().PouncerApp
        checker = types.SimpleNamespace(asked=[], known={}, watch_s=120)
        checker.ask = lambda call, khz=None: checker.asked.append(call)
        checker.digital = lambda call, khz: checker.known.get(call, "")
        f = types.SimpleNamespace(pskr=checker, _overlap_keys=set(), spots={}, _dirty=False,
                                  worked=types.SimpleNamespace(contest_name=contest))
        for n in ("_check_overlap", "_relabel_overlap", "_phone_contest", "_serve_verdict"):
            setattr(f, n, getattr(P, n).__get__(f))
        return f, checker

    def spot(self, khz=7076.0):
        return Spot(dxcall="K1ABC", freq_khz=khz, mode="SSB", snr=None, wpm=None, spot_type="",
                    spotter="DL1X", time_utc="1200Z", received=time.time())

    def test_asked_then_relabelled(self) -> None:
        f, c = self._fake()
        s = self.spot()
        f._check_overlap(s)
        f.spots[s.key] = s
        self.assertEqual(c.asked, ["K1ABC"])
        f._relabel_overlap()
        self.assertEqual(s.mode, "SSB")                    # no answer yet: SSB
        c.known["K1ABC"] = "FT8"
        f._relabel_overlap()
        self.assertEqual(s.mode, "FT8")
        self.assertTrue(f._dirty)

    def test_also_in_ssb_contest_not_elsewhere(self) -> None:
        f, c = self._fake(contest="CQWWSSB")
        f._check_overlap(self.spot())                     # ZL4AS on 7074 in CQWW SSB: asked
        f2, c2 = self._fake()
        f2._check_overlap(self.spot(7150.0))
        self.assertEqual((c.asked, c2.asked), (["K1ABC"], []))

    def cw(self, khz):
        return Spot(dxcall="K1ABC", freq_khz=khz, mode="CW", snr=20, wpm=28, spot_type="CQ",
                    spotter="S53WW-#", time_utc="1200Z", received=time.time())

    def test_cw_in_ft8_ft4_windows_asked(self) -> None:
        for khz in (3574.0, 7048.5, 14075.0, 14081.0, 21075.0, 28075.0):
            f, c = self._fake()
            f._check_overlap(self.cw(khz))
            self.assertEqual(c.asked, ["K1ABC"], khz)
        for khz in (3525.0, 7025.0, 14030.0, 21071.0, 28030.0):     # normal CW: not asked
            f, c = self._fake()
            f._check_overlap(self.cw(khz))
            self.assertEqual(c.asked, [], khz)

    def test_cw_ft8_confirmed_leaves_cw_real_cw_stays(self) -> None:
        f, c = self._fake()
        s = self.cw(14075.0)
        f._check_overlap(s)
        f.spots[s.key] = s
        f._relabel_overlap()
        self.assertEqual(s.mode, "CW")
        c.known["K1ABC"] = "FT8"
        f._relabel_overlap()
        self.assertEqual(s.mode, "FT8")
        f2, c2 = self._fake()
        s2 = self.cw(14081.0)
        s2.received -= 200                              # watched 2 min, no FT4 report
        f2._check_overlap(s2)
        f2.spots[s2.key] = s2
        f2._relabel_overlap()
        self.assertEqual((s2.mode, f2._overlap_keys), ("CW", set()))

    def test_suppressed_cw_repeats_release_original_once(self):
        from pouncer.collector import Collector
        f, _ = self._fake()
        f.cfg = types.SimpleNamespace(cluster_merge=True)
        now = 1797746880
        f._collector = Collector(clock=lambda: now)
        f._overlap_since = {}
        sent = []
        f._dxc = types.SimpleNamespace(publish=lambda spot: sent.append(spot) or True)
        s = self.cw(7049.2)
        f.spots[s.key] = s
        def report(rx, mode="CW", freq=7049.2):
            wire = f"DX de {rx}-#: {freq} K1ABC {mode} 14 dB CQ 0608Z".encode()
            return f._collector.engine.process("rbn", "rbn", wire)
        self.assertTrue(report("S53WW"))
        f._check_overlap(s)
        f._serve_held = {s.key: s}
        self.assertFalse(report("ON6URE-1"))
        self.assertFalse(report("ON6URE-2"))
        report("DL1A", "FT4")
        report("DJ1B", freq=7049.4)
        f._relabel_overlap()
        self.assertEqual(sent, [])
        self.assertFalse(report("G4ZFE"))
        f._relabel_overlap()
        f._relabel_overlap()
        self.assertEqual(sent, [s])
        self.assertFalse(f._serve_held or f._overlap_keys or f._overlap_since)

    def test_trusted_replacement_retires_hold_and_respects_digital_match(self):
        for known in ("", "FT4"):
            f, checker = self._fake()
            f._telnet_clients = {1: types.SimpleNamespace(name="telnet", collector_role="cluster")}
            f._overlap_since = {}
            first = self.cw(7048.5)
            f._check_overlap(first)
            f._serve_held = {first.key: first}
            new = self.cw(7048.5)
            new.feed_id, new.quality = "telnet", 9
            checker.known[new.dxcall] = known
            f._check_overlap(new)
            self.assertEqual(new.mode, known or "CW")
            self.assertFalse(f._serve_held or f._overlap_keys or f._overlap_since)

    def test_cw_repeat_does_not_restart_the_watch(self):
        f, _ = self._fake()
        f._overlap_since = {}
        first = self.cw(7048.5)
        first.received -= 155
        f._check_overlap(first)
        newer = self.cw(7048.5)
        f._check_overlap(newer)
        f.spots[newer.key] = newer
        f._relabel_overlap()
        self.assertFalse(f._overlap_keys or f._overlap_since)

    def test_cw_alert_not_held(self) -> None:
        from tests.test_so2r import _import_app
        P = _import_app().PouncerApp
        from pouncer.alerts import AlertWatch
        s = self.cw(14081.0)
        shown = []
        f = types.SimpleNamespace(_overlap_keys={s.key}, _overlap_since={},
                                  ALERT_HOLD_S=30, _alerts=AlertWatch(warmup_s=0),
                                  _row_key=lambda x: x.key,
                                  cfg=types.SimpleNamespace(alert_popup=True, alert_sound=False),
                                  _show_alert=lambda sp, text: shown.append(sp))
        P._check_alerts(f, [s])
        self.assertEqual(shown, [s])

    def test_alert_waits_for_the_answer(self) -> None:
        from tests.test_so2r import _import_app
        P = _import_app().PouncerApp
        from pouncer.alerts import AlertWatch
        s = self.spot()
        shown = []
        f = types.SimpleNamespace(_overlap_keys={s.key}, _overlap_since={s.key: time.time()},
                                  ALERT_HOLD_S=30, _alerts=AlertWatch(warmup_s=0),
                                  _row_key=lambda x: x.key,
                                  cfg=types.SimpleNamespace(alert_popup=True, alert_sound=False),
                                  _show_alert=lambda sp, text: shown.append(sp))
        P._check_alerts(f, [s])
        self.assertEqual(shown, [])                       # still waiting for PSK Reporter
        f._overlap_since[s.key] -= 31
        P._check_alerts(f, [s])
        self.assertEqual(shown, [s])                      # no FT8 answer: it is SSB, alert


if __name__ == "__main__":
    unittest.main()
