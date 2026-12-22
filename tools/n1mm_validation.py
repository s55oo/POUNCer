"""Audit replay coverage against an offline S53M N1MM SQLite snapshot."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

if __package__:
    from .cqww_validate import Index, adif, compare, utc
else:
    from cqww_validate import Index, adif, compare, utc

CONTESTS = {"9ADX": (1797688800, 24), "CQWWCW": (1795824000, 48)}


def contacts(db, contest):
    start, hours = CONTESTS[contest]
    rows = db.execute("""
        SELECT Call,CAST(strftime('%s',TS) AS INTEGER) AS epoch,Freq,
               IsRunQSO,IsMultiplier1,IsMultiplier2
        FROM DXLOG WHERE ContestName=? AND StationPrefix='S53M' AND Mode='CW'
            AND ContestNR>0 AND epoch>=? AND epoch<? ORDER BY TS
    """, (contest, start, start + hours*3600))
    return [(call, t, round(khz*1000), bool(run), bool(m1 or m2))
            for call, t, khz, run, m1, m2 in rows]


def check_exports(qsos, contest, export):
    if contest == "CQWWCW":
        if Counter(qsos) != Counter(adif(export)):
            raise ValueError("CQWW records differ from ADIF")
    else:
        def key(q):
            call, t, hz, *_ = q
            return (call, datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H%M"),
                    (hz+500)//1000)
        with export.open(encoding="latin1") as src:
            logged = [line.split() for line in src if line.startswith("QSO:")]
        reference = Counter((r[8], r[3]+" "+r[4], int(r[1])) for r in logged
                            if r[2]=="CW" and "2026-12-19 1400" <= r[3]+" "+r[4] < "2026-12-20 1400")
        if reference != Counter(map(key, qsos)):
            raise ValueError("9A records differ from Cabrillo after rounding")


def assess(qsos, base, trial, prior):
    groups = {"run": [("S53M", t, hz) for _, t, hz, run, _ in qsos if run],
              "nonrun": [row for row in qsos if not row[3]],
              "nonrun_mult": [row for row in qsos if not row[3] and row[4]]}
    result = {}
    for key, targets in groups.items():
        stats, changes = compare(targets, base, trial)
        result[key] = dict(stats, changes=changes)
    lost = base.by_call.keys() - trial.by_call.keys()
    result["lost_calls"] = len(lost)
    result["lost_with_prior_s53m_contacts"] = sorted(lost & prior)
    result["own_changes"] = []
    for t, hz in base.by_call.get("S53M", []):
        if trial.match("S53M", t, hz, 0, 0):
            continue
        nearest = min((ts-t for ts, f in trial.by_call.get("S53M", [])
                       if abs(f-hz) <= 200 and abs(ts-t) <= 180), key=abs, default=None)
        support = sum(abs(ts-t) <= 90 and abs(f-hz) <= 200 for _, ts, f in groups["run"])
        result["own_changes"].append([utc(t), hz/1000, nearest, support])
    return result


def main(args):
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        qsos = contacts(db, args.contest)
        if not qsos:
            raise ValueError("No matching S53M contacts")
        check_exports(qsos, args.contest, args.export)
        prior = {c for c, in db.execute("""
            SELECT DISTINCT Call FROM DXLOG WHERE Mode='CW' AND ContestNR>0
                AND StationPrefix='S53M' AND TS < '2026-01-01'""")}
    base = Index(args.base)
    print(json.dumps({"pre2026_calls": len(prior), "contacts": len(qsos),
                      "results": {str(path): assess(qsos, base, Index(path), prior)
                                  for path in args.trials}}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Closed snapshot with no pending writes")
    parser.add_argument("contest", choices=CONTESTS)
    parser.add_argument("export", type=Path, help="CQWW ADIF or 9A Cabrillo")
    parser.add_argument("base", type=Path)
    parser.add_argument("trials", type=Path, nargs="+")
    main(parser.parse_args())
