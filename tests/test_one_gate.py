"""One gate (v0.7.251): what doesn't go to port 10000 doesn't go into the list."""

import types
import unittest

from pouncer.rbn import parse_spot


def _app():
    from tests.test_so2r import _import_app
    return _import_app()


CW = "DX de S50ARX-#:   7022.0  S53A         CW    19 dB  28 WPM  CQ      1139Z"


class GateTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.app = _app()
        except Exception as exc:  # noqa: BLE001 - needs tkinter
            self.skipTest(f"app not importable here: {exc}")
        self.cfg = types.SimpleNamespace(follow_modes=("CW",), hide_warc=True, hide_60m=False,
                                         cluster_people_all=False)
        self.f = types.SimpleNamespace(cfg=self.cfg)

    def spot(self, line=CW, **kw):
        s = parse_spot(line)
        for k, v in kw.items():
            setattr(s, k, v)
        return s

    def test_in(self) -> None:
        self.assertEqual(self.app.gate_reason(self.f, self.spot()), "")

    def test_warc_ft8_and_no_call_out(self) -> None:
        g = self.app.gate_reason
        self.assertEqual(g(self.f, self.spot(CW.replace("7022.0", "10112.0"))), "WARC / 60 m")
        self.assertEqual(g(self.f, self.spot(mode="FT8")), "FT8")
        self.assertEqual(g(self.f, self.spot(CW.replace("S53A ", "C    "))), "no callsign")

    def test_ft8_in_when_wanted(self) -> None:
        self.cfg.follow_modes = ("CW", "FT8")
        self.assertEqual(self.app.gate_reason(self.f, self.spot(mode="FT8")), "")

    def test_warc_in_when_not_excluded(self) -> None:
        self.cfg.hide_warc = False
        self.assertEqual(self.app.gate_reason(self.f, self.spot(CW.replace("7022.0", "10112.0"))), "")


if __name__ == "__main__":
    unittest.main()
