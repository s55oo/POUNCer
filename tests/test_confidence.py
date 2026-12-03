"""Confidence 0 - 100 from the spot collector's evidence (v0.7.252)."""

import unittest

from pouncer.confidence import Evidence, score


class ScoreTests(unittest.TestCase):
    def test_score(self) -> None:
        self.assertEqual(score(1), 35)
        self.assertEqual(score(2), 60)
        self.assertEqual(score(1, quality=9), 90)            # 9 skimmers merged upstream
        self.assertEqual(score(1, validated=True), 85)       # GoCluster V
        self.assertEqual(score(3, backed=True), 77)
        self.assertEqual(score(2, corrected=True), 45)
        self.assertEqual(score(0, person=True), 60)
        self.assertEqual(score(20, backed=True), 95)
        self.assertGreaterEqual(score(0), 5)


class EvidenceTests(unittest.TestCase):
    def test_receivers_counted_once_and_near(self) -> None:
        now = [1000.0]
        e = Evidence(clock=lambda: now[0])
        e.note("SQ6OEP", "40m", 7022.0, "G4ZFE-#", quality=9)
        e.note("SQ6OEP", "40m", 7022.1, "G4ZFE-1")          # same receiver (SSID)
        e.note("SQ6OEP", "40m", 7022.0, "OE9GHV-#")
        e.note("SQ6OEP", "40m", 7025.0, "S53A-#")           # 3 kHz away: not here
        self.assertEqual(e.count("sq6oep", "40m", 7022.0), (2, 0, False))   # latest per receiver
        e.note("SQ6OEP", "40m", 7022.0, "DL1ABC-#", quality=9)
        self.assertEqual(e.count("SQ6OEP", "40m", 7022.0), (3, 9, False))

    def test_old_reports_age_out(self) -> None:
        now = [1000.0]
        e = Evidence(clock=lambda: now[0])
        e.note("K1ABC", "20m", 14025.0, "W3LPL-#", validated=True)
        now[0] += 601
        self.assertEqual(e.count("K1ABC", "20m", 14025.0), (0, 0, False))
        e.prune()
        self.assertEqual(e._by, {})


if __name__ == "__main__":
    unittest.main()
