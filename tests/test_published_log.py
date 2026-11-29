"""cache/published.log: every line sent to port 10000; a line without a
callsign after the frequency is never sent (v0.7.250)."""

import os
import tempfile
import unittest

from pouncer import clusterserver as cs


class LineTests(unittest.TestCase):
    def test_line_call(self) -> None:
        ok = ["DX de S50ARX-#:   7067.10  S53A        CW 19 dB 28 WPM - JN65 V 1139Z",
              "DX de G4ZFE-#:    7022.0  SQ6OEP       CW  14dB Q:9* Z:14,15  0948Z",
              "DX de N9RU:        474.3  W3TS         CW              0120Z"]
        bad = ["DX de S50ARX-#:   7067.10  C           CW 19 dB 28 WPM - JN65 V 1139Z",
               "DX de DL1ABC-#: 28024.5 CQ CW 12 dB 1328Z", "garbage"]
        for line in ok:
            self.assertTrue(cs.line_call_ok(line), line)
        for line in bad:
            self.assertFalse(cs.line_call_ok(line), line)

    def test_log_file(self) -> None:
        d = tempfile.mkdtemp()
        cs.PUBLISHED_LOG = os.path.join(d, "published.log")
        try:
            cs.log_published("DX de X-#: 7000.0 S53A CW 0000Z")
            cs.log_published("DX de X-#: 7000.0 C CW 0000Z", "NOT SENT (no callsign after the frequency)")
            text = open(cs.PUBLISHED_LOG, encoding="utf-8").read().splitlines()
            self.assertTrue(text[0].endswith("\tDX de X-#: 7000.0 S53A CW 0000Z"))
            self.assertIn("\tNOT SENT (no callsign after the frequency)\t", text[1])
        finally:
            cs.PUBLISHED_LOG = ""


if __name__ == "__main__":
    unittest.main()
