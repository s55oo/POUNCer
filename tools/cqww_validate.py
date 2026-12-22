"""Compare continuous CQWW CW 2026 replays with log receipts, ADIF and DX Spider."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pouncer.bands import band_from_khz
from pouncer.cty import CtyDB

START = 1795824000
END = START + 48*3600
BANDS = {"160m", "80m", "40m", "20m", "15m", "10m"}


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%d %H:%M:%S")


def records(path):
    with path.open(newline="") as src:
        yield from csv.DictReader(src)


def adif(path):
    # Both N1MM exports have ASCII field labels and values.
    text = path.read_text(encoding="latin1")
    for record in re.split("<EOR>", text, flags=re.I):
        fields = {m[1].upper(): record[m.end():m.end()+int(m[2])].upper()
                  for m in re.finditer(r"<(\w+):(\d+)(?::\w+)?>", record)}
        if fields.get("CONTEST_ID") != "CQ-WW-CW" or fields.get("MODE") != "CW":
            continue
        dt = datetime.strptime(fields["QSO_DATE"] + fields["TIME_ON"], "%Y%m%d%H%M%S")
        t = int(dt.replace(tzinfo=timezone.utc).timestamp())
        hz = round(float(fields["FREQ"]) * 1000000)
        if START <= t < END and fields["BAND"].lower() in BANDS:
            yield (fields["CALL"], t, hz, fields["APP_N1MM_ISRUNQSO"] == "1",
                   "1" in (fields.get("APP_N1MM_MULT1"), fields.get("APP_N1MM_MULT2")))


def dx_spider(folder):
    for day in (332, 333):
        with (folder / f"{day}.dat").open(encoding="latin1") as src:
            for line in src:
                khz, call, stamp, comment = line.split("^")[:4]
                if (START <= int(stamp) < END and band_from_khz(float(khz)) in BANDS
                        and re.search(r"\bCW\b", comment.upper())):
                    yield call.upper(), int(stamp), round(float(khz)*1000)


class Index:
    def __init__(self, path):
        self.by_call = defaultdict(list)
        self.bands = Counter()
        for r in records(path):
            call, t, hz = r["call"], int(r["utc"]), int(r["output_hz"])
            self.by_call[call].append((t, hz))
            self.bands[call, band_from_khz(hz/1000)] += 1
        for spots in self.by_call.values():
            spots.sort()

    def match(self, call, t, hz, lo=-180, hi=0, radius=200):
        spots = self.by_call.get(call, ())
        i = bisect_left(spots, (t+lo,))
        while i < len(spots) and spots[i][0] <= t+hi:
            if abs(spots[i][1]-hz) <= radius:
                return True
            i += 1
        return False


def compare(targets, base, trial, **opts):
    stats = dict(total=0, current=0, trial=0, lost=0, gained=0)
    changed = []
    for call, t, hz, *_ in targets:
        a, b = [idx.match(call, t, hz, **opts) for idx in (base, trial)]
        stats["total"] += 1
        stats["current"] += a
        stats["trial"] += b
        stats["lost"] += a and not b
        stats["gained"] += b and not a
        if a != b:
            changed.append([call, utc(t), hz/1000, "lost" if a else "gained"])
    return stats, changed


def public_lists(folder):
    html = (folder/"logs.html").read_text(encoding="latin1")
    if "Logs received for 2026 CQ WW DX Contest CW" not in html:
        raise ValueError("Check CQ WW receipt year")
    submitted = set(re.findall(r"<tr>\s*<td>([^<>]+)</td>\s*<td class='no-wrap'>", html))
    page = (folder/"ops.html").read_text(encoding="latin1")
    ops = {re.sub("<[^>]+>", "", x).strip().upper()
           for x in re.findall(r'<td class="call">(.*?)</td>', page)}
    if not submitted or not ops:
        raise ValueError("Unrecognised reference HTML")
    return submitted, ops


def coverage(base, trial, group):
    a, b = [{key for key in idx.bands if key[0] in group and key[1] in BANDS} for idx in (base, trial)]
    ac, bc = [set(idx.by_call) & group for idx in (base, trial)]
    return dict(reference=len(group), current=len(ac), trial=len(bc),
                lost=sorted(ac-bc), gained=sorted(bc-ac), current_bands=len(a),
                trial_bands=len(b), lost_bands=len(a-b), gained_bands=len(b-a))


def impact(base, trial, folder, groups, flags):
    """Count baseline events whose nearby coverage changed, once per baseline output."""
    counts = defaultdict(Counter)
    causes = {(r["call"], int(r["utc"]), int(r["hz"])): r for r in flags}
    with (folder/"events.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["call", "November UTC", "kHz", "outcome", "nearest delta s",
                         "direct hold rival", "support", "rival support", *groups])
        for call, spots in sorted(base.by_call.items()):
            other = trial.by_call.get(call, [])
            labels = ["all"] + [name for name, calls in groups.items() if call in calls]
            for t, hz in spots:
                lo = bisect_left(other, (t-180,))
                hi = bisect_left(other, (t+181,), lo)
                delta = min((stamp-t for stamp, f in other[lo:hi] if abs(f-hz) <= 200),
                            key=abs, default=None)
                outcome = ("absent" if delta is None else "later" if delta > 0 else
                           "earlier" if delta < 0 else "same")
                for label in labels:
                    counts[label][outcome] += 1
                if delta != 0:
                    cause = causes.get((call, t, hz), {})
                    writer.writerow([call, utc(t), hz/1000, outcome, delta,
                                     cause.get("rival", ""), cause.get("support", ""),
                                     cause.get("rival_support", ""),
                                     *(int(call in group) for group in groups.values())])
    return counts


def run(folder, logs, session):
    meta = [json.loads((folder / f"{name}.json").read_text()) for name in ("base", "trial")]
    if any(m["reports"] != 15780787 for m in meta):
        raise ValueError("Expected complete 2026 two-day input")
    base, trial = [Index(folder / f"{name}.csv") for name in ("base", "trial")]
    submitted, ops = public_lists(folder)
    with zipfile.ZipFile(session) as z:
        db = CtyDB.from_text(z.read("cache/cty.dat").decode("latin1"))
    entities = {c: ent.prefix for c in submitted if (ent := db.lookup(c))}
    sizes = Counter(entities.values())
    rare = {c for c, e in entities.items() if sizes[e] <= 3}
    summary = {}
    groups = {"submitted": submitted, "announced": ops, "sparse": rare}
    deltas = []
    logs_seen = []
    for path in logs:
        qsos = list(adif(path))
        if not qsos:
            raise ValueError(f"No contest contacts in {path}")
        worked = {q[0] for q in qsos}
        logs_seen.append(worked)
        for label, rows in (("all", qsos), ("nonrun", [q for q in qsos if not q[3]]),
                            ("nonrun_mult", [q for q in qsos if not q[3] and q[4]])):
            key = path.stem + "_" + label
            summary[key], changes = compare(rows, base, trial)
            if label == "nonrun":
                deltas.extend([[key]+row for row in changes])
    groups["either_log"] = set.union(*logs_seen)
    groups["both_logs"] = set.intersection(*logs_seen)
    dx = sorted(dx_spider(folder), key=lambda x: x[1])
    summary["dx"], changes = compare(dx, base, trial, hi=180)
    deltas.extend([["DX"]+row for row in changes])
    for name, calls in groups.items():
        summary[name] = coverage(base, trial, calls)
        summary[name]["dx"], _ = compare((row for row in dx if row[0] in calls), base, trial, hi=180)
    all_calls = set(base.by_call) | set(trial.by_call)
    summary["all"] = coverage(base, trial, all_calls)
    summary["totals"] = [sum(idx.bands.values()) for idx in (base, trial)]
    flags = list(records(folder/"trial.holds.csv"))
    if len(flags) != meta[1]["reasons"].get("cw-alias", meta[1]["reasons"].get("trial-alias", 0)):
        raise ValueError("Incomplete trial hold trace")
    summary["hold_evidence"] = dict(Counter(
        ("submitted" if r["call"] in submitted else "unlisted") + "_vs_" +
        ("submitted" if r["rival"] in submitted else "unlisted") for r in flags))
    summary["events"] = impact(base, trial, folder, groups, flags)
    holds = Counter(r["call"] for r in flags)
    summary["held_calls"] = len(holds)
    summary["unchanged_sequences"] = {
        label: sum(base.by_call.get(c, []) == trial.by_call.get(c, []) for c in group
                   if c in base.by_call) for label, group in groups.items()
    }
    with (folder/"review.csv").open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["call", "current", "trial", "holds", "submitted", "announced",
                         "entity", "entity entries", "in either log", "in both logs",
                         "lost bands", "gained bands"])
        for c in sorted(all_calls | ops | set(holds)):
            a, b = [len(idx.by_call.get(c, ())) for idx in (base, trial)]
            bands = [{k for k in BANDS if idx.bands[c, k]} for idx in (base, trial)]
            if c in ops or c in holds or a != b or bands[0] != bands[1]:
                writer.writerow([c, a, b, holds[c], int(c in submitted), int(c in ops),
                                 entities.get(c, ""), sizes[entities[c]] if c in entities else "",
                                 int(c in groups["either_log"]), int(c in groups["both_logs"]),
                                 " ".join(sorted(bands[0]-bands[1])), " ".join(sorted(bands[1]-bands[0]))])
    with (folder/"changed-matches.csv").open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["source", "call", "November UTC", "kHz", "change"])
        writer.writerows(deltas)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("session", type=Path)
    parser.add_argument("logs", nargs=2, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.logs, args.session), indent=2))
