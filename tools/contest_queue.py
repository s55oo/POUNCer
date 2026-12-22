"""Exercise the actual desktop drain with fake radio and team endpoints."""
import argparse
import json
from pathlib import Path
import time
import tkinter
from replay import reports
from pouncer.collector import Collector
from pouncer.rbn import parse_spot
from tests.test_collector_regressions import AuditedAppTests


def benchmark(path, count):
    app_class, app, served = AuditedAppTests().app()
    loop = tkinter.Tcl()
    app.root = loop
    app._drain_scheduled = False
    app._continue_drain = app_class._continue_drain.__get__(app)
    sample = reports(path, count)
    now = sample[0][0]
    app._collector = Collector({"contest_cw": True}, clock=lambda: now)
    app._collector.evidence.clock = lambda: now
    for _, wire in sample:
        spot = parse_spot(wire.decode("latin1"))
        if spot is not None:
            spot.arrived = spot.received = now
            spot.feed_id = "rbn"
            app._collector_incoming.put(spot)
    expected = app._collector_incoming.qsize()
    durations = []

    def drain():
        start = time.perf_counter()
        app_class._drain_spots(app)
        durations.append(1000 * (time.perf_counter()-start))

    app._drain_spots = drain
    begin = time.perf_counter()
    drain()
    while app._drain_scheduled:
        if time.perf_counter()-begin > 60:
            raise TimeoutError("continuations did not drain the queues")
        loop.dooneevent(0)
    elapsed = time.perf_counter()-begin
    processed = app._collector.engine.snapshot()["received_lines"]
    if processed != expected or not app.spot_queue.empty() or app._selected_pending:
        raise AssertionError("incomplete queue drain")
    durations.sort()
    print(json.dumps(dict(processed=processed, served=len(served), seconds=elapsed,
                          callbacks=len(durations), rate=processed/elapsed,
                          p99_ms=durations[int(.99*len(durations))], max_ms=max(durations))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cqww", type=Path)
    parser.add_argument("--count", type=int, default=20000)
    args = parser.parse_args()
    benchmark(args.cqww, args.count)
