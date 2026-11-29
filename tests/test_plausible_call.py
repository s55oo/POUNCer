"""A busted decode ('C', 'CQ', 'TEST') is never sent to N1MM as a callsign (v0.7.249)."""

import types
import unittest

from pouncer.rbn import parse_spot, plausible_call
from pouncer.collector import Collector

BUSTED = "DX de S50ARX-#:   7067.10  C           CW 19 dB 28 WPM         - JN65 V 1139Z"
GOOD = "DX de S50ARX-#:   7067.10  S53A        CW 19 dB 28 WPM         - JN65 V 1139Z"


class PlausibleTests(unittest.TestCase):
    def test_calls(self) -> None:
        for c in ("S53A", "4U1UN", "TK0C", "OE/DJ1CW", "K1ABC/P", "3X4U"):
            self.assertTrue(plausible_call(c), c)
        for c in ("C", "CQ", "TEST", "", "73", "5W", "QRZ"):
            self.assertFalse(plausible_call(c), c)

    def test_wanted_says_no(self) -> None:
        cfg = types.SimpleNamespace(follow_modes=("CW",), hide_beacons=True)
        app = types.SimpleNamespace(cfg=cfg, spotter_filter=None, spotted_filter=None)
        self.assertFalse(Collector.wanted(app, parse_spot(BUSTED)))
        self.assertEqual(parse_spot(GOOD).dxcall, "S53A")


if __name__ == "__main__":
    unittest.main()
