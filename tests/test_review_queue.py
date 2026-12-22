"""Finite bursts, publication backpressure and incremental filter replay."""
from dataclasses import replace
import itertools
import queue
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pouncer.rbn import parse_spot
from tests import test_collector_regressions as bridge
from tests.test_collector_spot_processing import START, line


class QueueReviewTests(unittest.TestCase):
    def setUp(self):
        cls, self.app, self.served = bridge.AuditedAppTests().app()
        app = self.app
        self.callbacks = []
        app.root = SimpleNamespace(after=lambda ms, fn: self.callbacks.append(fn))
        app._drain_scheduled = False
        app._continue_drain = cls._continue_drain.__get__(app)
        app._drain_spots = cls._drain_spots.__get__(app)
        self.spot = replace(parse_spot(line().decode()), received=START, feed_id='telnet')

    def test_saturated_direct_queue_keeps_complete_result_batch(self):
        app = self.app
        app.spot_queue = queue.Queue(maxsize=1)
        app.spot_queue.put(self.spot)
        selected = [replace(self.spot, dxcall=f'JA{i}XYZ') for i in range(510)]
        app._collector_incoming.put(self.spot)
        app._collector_incoming.put(self.spot)
        with patch.object(app._collector, 'process', side_effect=[selected, []]) as process:
            with patch('pouncer.app.time.perf_counter', side_effect=itertools.count()):
                app._drain_spots()
                self.assertEqual(len(self.served), 8)
                self.assertEqual(process.call_count, 1)
                self.assertEqual(app._collector_incoming.qsize(), 1)
            while self.callbacks:
                self.callbacks.pop(0)()
        self.assertCountEqual([s.dxcall for s in self.served],
                              [s.dxcall for s in selected] + [self.spot.dxcall])

    def test_pending_replay_rechecks_current_receiver_filter(self):
        from pouncer.app import readmit_spots
        app = self.app
        app._collector._remember([self.spot, replace(self.spot, dxcall="K1ABC")])
        readmit_spots(app)
        app._drain_spots()
        self.assertEqual(len(app._selected_pending), 2)
        app.spotter_filter = SimpleNamespace(accept=lambda call: False)
        readmit_spots(app)
        app._drain_spots()
        self.assertFalse(app._selected_pending)
        self.assertFalse(self.served)
        self.assertFalse(app.spots)

    def test_readmission_takes_slices_and_progresses_while_busy(self):
        from pouncer.app import readmit_spots
        app = self.app
        app._collector_incoming = queue.Queue(maxsize=16)
        for _ in range(16):
            app._collector_incoming.put(('rbn', 0))
            app.spot_queue.put(self.spot)
        replay = [replace(self.spot, dxcall=f'JA{i}XYZ') for i in range(21)]
        app._collector._remember(replay)
        readmit_spots(app)
        with patch('pouncer.app.time.perf_counter', side_effect=itertools.count()):
            app._drain_spots()
            self.assertEqual(len(app._selected_pending), 8)
            self.assertFalse(app.spot_queue.empty())
            self.assertFalse(app._collector_incoming.empty())
            for _ in range(12):
                if not self.callbacks:
                    break
                self.callbacks.pop(0)()
        self.assertFalse(self.callbacks)
        self.assertEqual([s.dxcall for s in self.served if s.dxcall != self.spot.dxcall],
                         [s.dxcall for s in replay])
