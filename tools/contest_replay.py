"""Replay daily RBN archives through one POUNCer engine, in archive order."""
import argparse
from collections import Counter
from contextlib import ExitStack
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pouncer.native import NativeProcessor, SpotProcessor

BANDS = {b"160m", b"80m", b"40m", b"20m", b"15m", b"10m"}


def reports(paths, start, hours=24):
    for path in paths:
        with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as stream:
            next(stream)
            last = None
            for line in stream:
                row = line.rstrip().split(b",")
                if len(row) != 13 or row[12] != b"CW" or row[4] not in BANDS:
                    continue
                stamp = row[10]
                if stamp != last:
                    last = stamp
                    t = int(datetime.fromisoformat(stamp.decode()).replace(tzinfo=timezone.utc).timestamp())
                if start-300 <= t < start+hours*3600:
                    wire = (b"DX de " + row[0] + b"-#: " + row[3] + b" " + row[5] +
                            b" CW " + row[9] + b" dB " + row[11] + b" WPM " + row[8] +
                            b" " + stamp[11:13] + stamp[14:16] + b"Z")
                    yield t, wire, row


def replay(paths, start, output, contest=True, trial=False, hours=24, continuity=False, history=None):
    engine = SpotProcessor({"contest_cw": contest}, clock=lambda: t)
    if continuity:
        known = []
        if history:
            if __package__:
                from .contest_shadow import histories
            else:
                from contest_shadow import histories
            known = sorted(histories(history))
        engine.core.enable_continuity_trial(known)
    elif trial:
        engine.core.enable_alias_trial()
    digest = hashlib.sha256()
    counts = Counter()
    begin = time.perf_counter()
    with ExitStack() as stack:
        dest = stack.enter_context(output.open("w", newline=""))
        if trial or continuity:
            holds = csv.writer(stack.enter_context(output.with_suffix(".holds.csv").open("w", newline="")))
            holds.writerow(["utc", "call", "hz", "rival", "support", "rival_support", "required"])
        writer = csv.writer(dest)
        writer.writerow(["utc", "call", "input_hz", "output_hz", "receiver", "reason", "basis"])
        for t, wire, row in reports(paths, start, hours):
            out = engine.process("rbn", "rbn", wire)
            ev = engine.last_evaluation or {}
            digest.update(json.dumps([t, ev, [b.hex() for b in out]], sort_keys=True).encode()+b"\n")
            if t < start:
                continue
            reason = ev.get("reason", "unparsed")
            counts[reason] += 1
            if (trial or continuity) and reason == "trial-alias":
                holds.writerow([t, ev["call"], round(ev["frequency_hz"]), ev["occupant"],
                                ev["support"], ev["occupant_support"], ev["required"]])
            if out:
                selected = out[0].split()
                writer.writerow([t, selected[4].decode(), round(float(row[3])*1000),
                                 round(float(selected[3])*1000), row[0].decode(), reason,
                                 ev.get("frequency_basis", "")])
    print(json.dumps(dict(engine=SpotProcessor.__name__, seconds=time.perf_counter()-begin,
                          reports=sum(counts.values()), reasons=counts, digest=digest.hexdigest(),
                          snapshot=engine.snapshot()), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    parser.add_argument("--start", default="2026-12-19T14:00:00", help="UTC, ISO format")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--standard", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--continuity-trial", action="store_true")
    parser.add_argument("--history", type=Path, help="session.zip with historical SH6 shards")
    group.add_argument("--alias-trial", action="store_true", help="Rust-only experiment")
    args = parser.parse_args()
    if args.hours <= 0:
        parser.error("--hours must be positive")
    if args.history and not args.continuity_trial:
        parser.error("--history requires --continuity-trial")
    if (args.alias_trial or args.continuity_trial) and (args.standard or SpotProcessor is not NativeProcessor):
        parser.error("Trials require Rust and contest mode")
    dt = datetime.fromisoformat(args.start)
    start = (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()
    replay(args.archives, start, args.output, not args.standard, args.alias_trial, args.hours,
           args.continuity_trial, args.history)
