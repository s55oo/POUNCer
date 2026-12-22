"""Cross-day input and contact-window regression checks for the replay tools."""
import csv
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools.contest_replay import reports
from tools.cqww_validate import START, Index, adif, compare, impact


class ReplayValidation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_warmup_and_end_exclusive(self):
        path = self.root / "source.zip"
        stamps = ["27 23:54:59", "27 23:55:00", "28 00:00:00", "29 00:00:00",
                  "29 23:59:59", "30 00:00:00"]
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("source.csv", "header\n" + "".join(
                f"DE1A,DL,EU,14020,20m,TK0C,TK,EU,CQ,12,2026-11-{stamp},30,CW\n"
                for stamp in stamps))
        self.assertEqual([t-START for t, _, _ in reports([path], START)], [-300, 0])
        self.assertEqual([t-START for t, _, _ in reports([path], START, 48)],
                         [-300, 0, 86400, 172799])

    def index(self, name, rows):
        path = self.root / name
        with path.open("w", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["call", "utc", "output_hz"])
            writer.writerows(rows)
        return Index(path)

    def test_contact_loss_cannot_hide_behind_gain(self):
        hz = 14020000
        a = self.index("a", [("PJ2T", START-180, hz+200), ("PJ4T", START+1, hz)])
        b = self.index("b", [("PJ4T", START, hz), ("PJ2T", START-181, hz)])
        result, changes = compare([("PJ2T", START, hz), ("PJ4T", START, hz)], a, b)
        self.assertEqual(result, dict(total=2, current=1, trial=1, lost=1, gained=1))
        self.assertEqual(len(changes), 2)
        stats = impact(a, b, self.root, {"announced": {"PJ2T"}}, [])
        self.assertEqual(stats["announced"]["earlier"], 1)

    def test_exact_portable_call_and_mult(self):
        path = self.root / "qso.adi"
        path.write_text("<CALL:9>KH6/K1ABC <MODE:2>CW <QSO_DATE:8>20261128 "
                        "<TIME_ON:6>000012 <FREQ:7>7.01230 <CONTEST_ID:8>CQ-WW-CW "
                        "<BAND:3>40M <APP_N1MM_ISRUNQSO:1>0 <APP_N1MM_MULT2:1>1 <EOR>")
        self.assertEqual(list(adif(path)), [("KH6/K1ABC", START+12, 7012300, False, True)])
