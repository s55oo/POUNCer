"""Exercise the UI-thread collector in a Tcl event loop without opening radios or windows."""
import argparse
import json
from pathlib import Path
import time
import tkinter
from types import SimpleNamespace

from replay import reports
from pouncer.collector import Collector
from pouncer.native import SpotProcessor
from pouncer.rbn import parse_spot


def run(rows, batch):
    now = rows[0][0]
    collector = Collector({"contest_cw": True}, clock=lambda: now)
    collector.evidence.clock = lambda: now
    app = SimpleNamespace(cfg=SimpleNamespace(cluster_merge=True), spots={})
    loop = tkinter.Tcl()
    gaps = []
    position = sent = 0
    start = previous = time.perf_counter()

    def tick():
        nonlocal previous
        t = time.perf_counter()
        gaps.append(1000 * (t - previous))
        previous = t
        loop.after(1, tick)

    def process():
        nonlocal position, now, sent
        # Run outside Tcl callbacks so failures propagate.
        for now, wire in rows[position:position + batch]:
            spot = parse_spot(wire.decode("latin1"))
            if spot is not None:
                spot.feed_id = "rbn"
                spot.received = spot.arrived = now
                for selected in collector.process(app, spot):
                    app.spots[selected.key] = selected
                    sent += 1
        position += batch

    tick()
    while position < len(rows):
        process()
        loop.eval("update")
    seconds = time.perf_counter() - start
    gaps.sort()
    print(json.dumps(dict(engine=SpotProcessor.__name__, rows=len(rows), seconds=seconds,
                          processed=collector.engine.snapshot()["received_lines"],
                          selected=sent, visible=len(app.spots), rate=len(rows)/seconds,
                          ticks=len(gaps), p99_gap_ms=gaps[int(.99*len(gaps))],
                          max_gap_ms=max(gaps))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cqww", type=Path)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--limit", type=int, default=100000)
    args = parser.parse_args()
    if args.batch < 1 or args.limit < 1:
        parser.error("batch and limit must be positive")
    run(reports(args.cqww, args.limit), args.batch)
