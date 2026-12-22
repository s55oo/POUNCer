"""An N1MM run spot should precede the QSO on the station's own call."""
import sqlite3
import unittest

from tools.n1mm_validation import contacts, assess
from tools.cqww_validate import Index


class N1MMValidationTests(unittest.TestCase):
    def test_only_live_in_window_cw_rows(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("""CREATE TABLE DXLOG(Call,TS,Freq,IsRunQSO,IsMultiplier1,IsMultiplier2,
                                       ContestName,StationPrefix,Mode,ContestNR)""")
        db.executemany("INSERT INTO DXLOG VALUES(?,?,?,?,?,?,?,?,?,?)", [
            ("SN5N", "2026-11-29 17:57:39", 7013.09, 1, 0, 0, "CQWWCW", "S53M", "CW", 526),
            ("K1A", "2026-11-29 17:58:00", 7013, 0, 1, 0, "CQWWCW", "S53M", "CW", -1),
            ("K1B", "2026-11-30 00:00:00", 7013, 0, 0, 1, "CQWWCW", "S53M", "CW", 526),
        ])
        self.assertEqual(contacts(db, "CQWWCW"), [("SN5N", 1795975059, 7013090, True, False)])

    def test_late_runner_and_prior_contact(self):
        class Replay:
            match = Index.match

            def __init__(self, spots):
                self.by_call = spots

        base = Replay({"S53M": [(100, 7013100)], "K1A": [(50, 7022000)]})
        trial = Replay({"S53M": [(112, 7013300)]})
        result = assess([("SN5N", 102, 7013090, True, False),
                         ("K1A", 60, 7022000, False, True)], base, trial, {"K1A"})
        self.assertEqual(result["run"]["lost"], 1)
        self.assertEqual(result["nonrun_mult"]["lost"], 1)
        self.assertEqual(result["lost_with_prior_s53m_contacts"], ["K1A"])
        self.assertEqual(result["own_changes"][0][-2:], [12, 1])
