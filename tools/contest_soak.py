"""Accelerated 48 h clock test of the collector using a repeating CW sample."""
import argparse
import json
import resource
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from replay import reports
from pouncer.collector import Collector
from pouncer.rbn import parse_spot


def run(path, hours, rate):
    sample = reports(path, 100000)
    start = now = sample[0][0]
    app = SimpleNamespace(cfg=SimpleNamespace(cluster_merge=True), spots={})
    collector = Collector({"contest_cw": True}, clock=lambda: now)
    collector.evidence.clock = lambda: now
    begin = time.monotonic()
    for second in range(hours * 3600):
        now = start + second
        if second % 60 == 0:
            stamp = time.strftime("%H%MZ", time.gmtime(now))
            app.spots = {k: s for k, s in app.spots.items() if now - s.received <= 600}
        if second % 3600 == 0:
            collector.engine.reset_source("rbn")
        for i in range(second * rate, (second + 1) * rate):
            wire = sample[i % len(sample)][1]
            spot = parse_spot(wire[:-5].decode("latin1") + stamp)
            if spot is None:
                continue
            spot.received = spot.arrived = now
            spot.feed_id = "rbn"
            for item in collector.process(app, spot):
                app.spots[item.key] = item
        if (second+1) % 3600 == 0:
            stats = collector.engine.snapshot()
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print(json.dumps(dict(hour=(second+1)//3600, seconds=time.monotonic()-begin,
                                  peak_mib=rss/(1048576 if sys.platform=="darwin" else 1024),
                                  visible=len(app.spots), waiting=len(collector.cw_waiting),
                                  selected=len(collector.selected), deferred=len(collector.deferred),
                                  measurements=stats["receiver_observations"],
                                  processed=stats["received_lines"])), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cqww", type=Path)
    parser.add_argument("--hours", type=int, default=48)
    parser.add_argument("--rate", type=int, default=10)
    args = parser.parse_args()
    run(args.cqww, args.hours, args.rate)
