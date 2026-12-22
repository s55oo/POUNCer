"""Flag weak one-edit neighbours using only reports already seen. Offline only."""
import argparse
from collections import defaultdict, deque
import csv
from pathlib import Path
import re
import sqlite3
import tempfile
from statistics import median
import zipfile

if __package__:
    from .contest_replay import reports
else:
    from contest_replay import reports


def one_edit(a, b):
    if len(a) > len(b):
        a, b = b, a
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(b) != len(a) + 1:
        return False
    return any(a == b[:i] + b[i+1:] for i in range(len(b)))


def histories(path):
    # Use only earlier years so this contest cannot validate its own spots.
    calls = set()
    with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "shard.sqlite"
        for i in range(256):
            db.write_bytes(archive.read(f"cache/SH6/logs_{i:02x}.sqlite"))
            conn = sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)
            try:
                calls.update(r[0].upper() for r in conn.execute(
                    "SELECT DISTINCT callsign FROM logs WHERE year BETWEEN 2020 AND 2025 "
                    "AND mode IN ('CW','MIXED','MIX') AND callsign IS NOT NULL"))
            finally:
                conn.close()
    return calls


class Window:
    def __init__(self):
        self.by_bin = defaultdict(dict)
        self.expiry = deque()

    def note(self, t, hz, call, receiver):
        while self.expiry and self.expiry[0][0] < t-180:
            then, bucket, key = self.expiry.popleft()
            entries = self.by_bin[bucket]
            if entries.get(key) == then:
                del entries[key]
            if not entries:
                del self.by_bin[bucket]
        key = (hz, call, re.sub(r"-\d+$", "", receiver.upper()))
        bucket = hz // 100
        self.by_bin[bucket][key] = t
        self.expiry.append((t, bucket, key))

    def rival(self, t, hz, call):
        votes = defaultdict(set)
        latest = {}
        for bucket in range(hz//100-1, hz//100+2):
            for (f, c, rx), when in self.by_bin.get(bucket, {}).items():
                if abs(f-hz) <= 100 and t-180 <= when <= t:
                    votes[c].add(rx)
                    latest[c] = max(latest.get(c, when), when)
        support = len(votes[call])
        candidates = [(len(v), c) for c, v in votes.items()
                      if len(v) >= max(10, support * 3) and t-latest[c] < 60 and one_edit(call, c)]
        if candidates:
            n, other = max(candidates)
            return other, len(votes[call]), n


def screen(paths, start, session, selections, output):
    history = histories(session)
    first, delays = {}, []
    window = Window()
    with selections.open() as src, output.open("w", newline="") as dest:
        selected = csv.DictReader(src)
        writer = csv.writer(dest)
        writer.writerow(["index", "utc", "hz", "call", "rival", "bases", "rival_bases",
                         "in_history", "rival_in_history"])
        target = next(selected, None)
        index = 0
        for t, _, row in reports(paths, start):
            hz, call, rx = round(float(row[3])*1000), row[5].decode(), row[0].decode()
            window.note(t, hz, call, rx)
            # Delay from first raw report for a call on a band. Restrict
            # to first sightings inside the window, so repeats do not count.
            key = call, row[4]
            first.setdefault(key, (t, hz))
            if target and (t, hz, call, rx) == (int(target["utc"]), int(target["input_hz"]),
                                               target["call"], target["receiver"]):
                initial = first[key]
                if initial and initial[0] >= start and abs(initial[1] - hz) <= 200 and initial[0] <= t:
                    delays.append(t-initial[0])
                first[key] = None
                result = window.rival(t, hz, call)
                if result:
                    writer.writerow([index, t, hz, call, *result, int(call in history),
                                     int(result[0] in history)])
                index += 1
                target = next(selected, None)
        if target:
            raise ValueError(f"unmatched selection {index}: {target}")

    if delays:
        delays.sort()
        print("First call/band selections near initial report", len(delays),
              "median seconds", median(delays), "p90 seconds", delays[int(.9 * len(delays))])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("session", type=Path)
    p.add_argument("selections", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("archives", type=Path, nargs="+")
    p.add_argument("--start", default=1797688800, type=int)
    args = p.parse_args()
    screen(args.archives, args.start, args.session, args.selections, args.output)
