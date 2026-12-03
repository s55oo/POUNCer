"""People's FT8 / FT4 spots follow the Spots modes (v0.7.251)."""
import types
import unittest

from pouncer.collector import Collector
from pouncer.rbn import parse_spot

PERSON = "DX de W7O:       14074.4  JH8ESQ       FT8  -12 dB                 1139Z"


def _spot(mode):
    s = parse_spot(PERSON)
    s.mode = mode
    s.source = s.feed_id = "telnet2"
    return s


def _cfg(modes):
    return types.SimpleNamespace(follow_modes=modes, cluster_people_all=True,
                                 telnet2_role="cluster", hide_warc=True, hide_60m=False)


class CollectorSide(unittest.TestCase):
    def test_person_ft8_out_unless_wanted(self):
        a = types.SimpleNamespace(cfg=_cfg(("CW",)))
        self.assertTrue(Collector.person(a.cfg, _spot("FT8")))
        self.assertFalse(Collector.wanted(a, _spot("FT8")))
        self.assertFalse(Collector.wanted(a, _spot("FT4")))
        a.cfg.follow_modes = ("CW", "FT8")
        self.assertTrue(Collector.wanted(a, _spot("FT8")))

    def test_person_ssb_still_passes(self):
        a = types.SimpleNamespace(cfg=_cfg(("CW",)))
        self.assertTrue(Collector.wanted(a, _spot("SSB")))


class GateSide(unittest.TestCase):
    def setUp(self):
        try:
            from tests.test_so2r import _import_app
            self.app = _import_app()
        except Exception as exc:  # noqa: BLE001 - needs tkinter
            self.skipTest(f"app not importable here: {exc}")

    def test_gate(self):
        f = types.SimpleNamespace(cfg=_cfg(("CW",)))
        self.assertEqual(self.app.gate_reason(f, _spot("FT4")), "FT4")
        self.assertEqual(self.app.gate_reason(f, _spot("SSB")), "")
        f.cfg.follow_modes = ("CW", "FT4")
        self.assertEqual(self.app.gate_reason(f, _spot("FT4")), "")


if __name__ == "__main__":
    unittest.main()
