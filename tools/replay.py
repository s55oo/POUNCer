"""Replay retained session evidence or timestamp-free CQWW wire lines."""
import argparse
import calendar
import gzip
import json
from pathlib import Path
import sys
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def session(path):
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if not name.startswith(('cache/published.log', 'cache/nonPublishedSpots.log')):
                continue
            with z.open(name) as stream:
                for line in stream:
                    i = line.find(b'DX de ')
                    if i < 21 or not line.startswith(b'2026-12-'):
                        continue
                    t = calendar.timegm(time.strptime(line[:19].decode(), '%Y-%m-%d %H:%M:%S'))
                    yield t, line[i:].rstrip(b'\r\n')


def reports(path, limit):
    if path.suffix == '.zip':
        return sorted(session(path), key=lambda x: x[0])[:limit]
    with gzip.open(path) as f:
        return [(1795948544, b.rstrip() + b' 1035Z') for b in f][:limit]


def run(rows, role, native, trace):
    if native:
        from pouncer.native import NativeProcessor as Engine
    else:
        from pouncer.spot_processing import SpotProcessor as Engine
    engine = Engine({'contest_cw': True}, clock=lambda: now)
    times = []
    start = time.perf_counter()
    for now, wire in rows:
        t = time.perf_counter_ns()
        out = engine.process(role, role, wire)
        times.append((time.perf_counter_ns()-t)/1000)
        if trace:
            trace.write(json.dumps([engine.last_evaluation, [b.hex() for b in out]],
                                   sort_keys=True) + '\n')
    elapsed = time.perf_counter() - start
    times.sort()
    print(json.dumps(dict(rows=len(rows), seconds=elapsed, rate=len(rows)/elapsed,
                          p99_us=times[int(.99*len(rows))], counts=engine.snapshot())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--native', action='store_true')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--trace', type=argparse.FileType('w'))
    parser.add_argument('--role', default='rbn', choices=['rbn', 'cluster', 'gocluster'])
    args = parser.parse_args()
    run(reports(args.path, args.limit), args.role, args.native, args.trace)
