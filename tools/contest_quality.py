"""Evaluate the 2026 9A replay against independent records and reviewed incidents."""
import argparse
from bisect import bisect_left
from collections import defaultdict, Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from statistics import median
import zipfile

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pouncer.cty import CtyDB

START = 1797688800


def timestamp(text):
    return int(datetime.strptime(text, "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc).timestamp())


def read_log(log, roles):
    with log.open(encoding="latin1") as stream:
        raw = [line.split() for line in stream if line.startswith("QSO:")]
    expected = Counter((timestamp(r[3]+" "+r[4]), int(r[1])*1000, r[8], r[2]) for r in raw)
    with roles.open(encoding="utf-8-sig") as src:
        entries = [(timestamp(r[0]), int(r[3])*1000, r[4], r[5], r[1], r[2])
                   for r in list(csv.reader(src))[1:]]
    actual = Counter((t, hz, call, "PH" if mode == "SSB" else mode)
                     for t, hz, call, _, _, mode in entries)
    if actual != Counter({k: n for k, n in expected.items() if START <= k[0] < START+86400}):
        raise ValueError("SH6 rows do not match in-contest Cabrillo entries")
    return [r[:5] for r in entries if r[5] == "CW"]


def dx_spider(paths):
    bands = [(1800, 2000), (3500, 4000), (7000, 7300), (14000, 14350),
             (21000, 21450), (28000, 29700)]
    for path in paths:
        with path.open(encoding="latin1") as src:
            for line in src:
                khz, call, stamp, comment = line.split("^")[:4]
                if (START <= int(stamp) < START+86400 and re.search(r"\bCW\b", comment.upper())
                        and any(a <= float(khz) <= b for a, b in bands)):
                    yield int(stamp), round(float(khz)*1000), call


def reviewed(path):
    with zipfile.ZipFile(path) as archive:
        rows = csv.reader(archive.read("review.csv").decode("utf-8-sig").splitlines())
        next(rows)
        for r in rows:
            if r[7] == "pass" and r[18] == "1" and int(r[8]) <= 2 and int(r[10]) >= 10:
                t = datetime.fromisoformat("2026-12-"+r[0]).replace(tzinfo=timezone.utc)
                yield int(t.timestamp()), round(float(r[2])*1000), r[3], r[9], r[12] if r[14]=="output" else ""


class Index:
    def __init__(self, rows, exclude=()):
        self.by_call = defaultdict(list)
        for i, row in enumerate(rows):
            if i not in exclude:
                self.by_call[row["call"]].append((int(row["utc"]), int(row["output_hz"]),
                                                  int(row["input_hz"])))
        for spots in self.by_call.values():
            spots.sort()

    def hits(self, call, hz, start, end, tolerance, field=1):
        spots = self.by_call.get(call, ())
        i = bisect_left(spots, (start,))
        while i < len(spots) and spots[i][0] <= end:
            if abs(spots[i][field] - hz) <= tolerance:
                yield spots[i]
            i += 1


def evaluate(index, qsos, dx, suspects, cty):
    stats = Counter()
    details = []
    countries = set()
    for t, hz, call, role, band in qsos:
        station = "S53M" if role == "RUN" else call
        hits = list(index.hits(station, hz, t-150, t+210, 600))
        before = list(index.hits(station, hz, t-180, t-1, 600))
        stats[role] += 1
        stats[role+"_near"] += bool(hits)
        stats[role+"_prior"] += bool(before)
        entity = cty.lookup(call)
        country = (band, entity.prefix) if entity else None
        first = country and country not in countries
        if first:
            countries.add(country)
            if role == "SEARCH":
                stats["first_country"] += 1
                stats["first_country_prior"] += bool(before)
        if role == "SEARCH":
            details.append([datetime.fromtimestamp(t, timezone.utc).strftime("%d %H:%M"),
                            call, hz/1000, entity.prefix if entity else "", int(bool(first)),
                            t-before[-1][0] if before else "", int(bool(hits))])
    offsets = []
    relative = []
    for t, hz, call in dx:
        stats["dx"] += 1
        stats["dx_input"] += any(index.hits(call, hz, t-180, t+180, 200, 2))
        matches = list(index.hits(call, hz, t-180, t+180, 200))
        if matches:
            stats["dx_output"] += 1
            near = min(matches, key=lambda spot: abs(spot[0]-t))
            offsets.append(abs(near[1]-hz))
            relative.append(near[0]-t)
    stats["median_dx_delta_hz"] = median(offsets) if offsets else None
    stats["median_dx_delta_s"] = median(relative) if relative else None
    for t, hz, call, rival, go in suspects:
        stats["cases"] += 1
        match = any(index.hits(call, hz, t-180, t+180, 200, 2))
        stats["retained"] += match
        if go == rival:
            stats["go_rival"] += 1
            stats["go_retained"] += match
    stats["TK0C"] = len(index.by_call.get("TK0C", []))
    stats["S53R"] = int(any(index.hits("S53R", 14012000, 1797766441, 1797766441, 200)))
    stats["selected"] = sum(map(len, index.by_call.values()))
    return dict(stats), details


def rows(path):
    with path.open() as src:
        return list(csv.DictReader(src))


def compare_trial(base, trial, qsos, dx):
    left, right = Index(base), Index(trial)

    def changes(targets, tolerance):
        lost = gained = 0
        for t, hz, call, lo, hi in targets:
            was, now = (any(index.hits(call, hz, t+lo, t+hi, tolerance))
                        for index in (left, right))
            lost += was and not now
            gained += now and not was
        return dict(lost=lost, gained=gained)

    return dict(calls_lost=sorted(left.by_call.keys() - right.by_call.keys()),
                calls_gained=sorted(right.by_call.keys() - left.by_call.keys()),
                dx=changes(((t, hz, call, -180, 180) for t, hz, call in dx), 200),
                prior_search=changes(((t, hz, call, -180, -1) for t, hz, call, role, _ in qsos
                                      if role == "SEARCH"), 600),
                near_search=changes(((t, hz, call, -150, 210) for t, hz, call, role, _ in qsos
                                     if role == "SEARCH"), 600))


def write_changes(path, base, trial, flags):
    index = Index(trial)
    candidates = {int(row["index"]): row for row in flags}
    with path.open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["Dec UTC", "call", "input kHz", "receiver", "trial status",
                         "closest trial delta s", "raw window rival", "raw bases",
                         "raw rival bases", "SH6 call", "SH6 rival"])
        for i, row in enumerate(base):
            call, t, hz = row["call"], int(row["utc"]), int(row["output_hz"])
            matches = list(index.hits(call, hz, t-180, t+180, 200))
            if any(spot[0] == t for spot in matches):
                continue
            status = ("shifted" if matches else "absent here" if call in index.by_call
                      else "absent all contest")
            delta = min((spot[0]-t for spot in matches), key=abs, default="")
            evidence = candidates.get(i, {})
            writer.writerow([datetime.fromtimestamp(t, timezone.utc).strftime("%d %H:%M:%S"),
                             call, int(row["input_hz"])/1000, row["receiver"], status, delta,
                             *(evidence.get(k, "") for k in ("rival", "bases", "rival_bases",
                                                            "in_history", "rival_in_history"))])


def main(args):
    with zipfile.ZipFile(args.session) as session:
        cty = CtyDB.from_text(session.read("cache/cty.dat").decode("latin1"))
    qsos = read_log(args.log, args.review / "S53M-QSOs.csv")
    dx = list(dx_spider(args.dx))
    suspects = list(reviewed(args.review / "9A-tables.zip"))
    base = rows(args.contest)
    flags = rows(args.flags)
    all_flags = {int(r["index"]) for r in flags}
    historical = {int(r["index"]) for r in flags if r["in_history"]=="0" and r["rival_in_history"]=="1"}
    for r in flags:
        spot = base[int(r["index"])]
        if (spot["call"], spot["utc"], spot["input_hz"]) != (r["call"], r["utc"], r["hz"]):
            raise ValueError("flags from different replay")
    result = {}
    report = {}
    for name, selected, omit in [("standard", rows(args.standard), set()), ("contest", base, set()),
                                 ("shadow", base, all_flags), ("history", base, historical)]:
        result[name], report[name] = evaluate(Index(selected, omit), qsos, dx, suspects, cty)
    if args.trial:
        trial = rows(args.trial)
        result["trial"], report["trial"] = evaluate(Index(trial), qsos, dx, suspects, cty)
        write_changes(args.output.with_suffix(".changes.csv"), base, trial, flags)
        result["changes"] = compare_trial(base, trial, qsos, dx)
    with args.output.open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["Dec UTC", "call", "kHz", "entity", "first CW band entity",
                         "contest prior seconds", "contest near", "standard prior seconds",
                         "shadow prior seconds", "history prior seconds", "trial prior seconds"])
        for i, contest in enumerate(report["contest"]):
            writer.writerow(contest+[report[name][i][5] if name in report else ""
                                     for name in ("standard", "shadow", "history", "trial")])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("log", "review", "session", "contest", "standard", "flags", "output"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--trial", type=Path)
    p.add_argument("--dx", nargs=2, type=Path, required=True)
    main(p.parse_args())
