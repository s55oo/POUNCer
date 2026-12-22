"""Exercise the revised CW policy through the desktop admission bridge."""
from types import SimpleNamespace
import unittest

from pouncer.collector import Collector
from pouncer.native import _pouncer
from tests import test_merge_served as bridge


@unittest.skipUnless(_pouncer, "requires the Rust extension")
class ContinuityBridgeTests(unittest.TestCase):
    setUp = bridge.CollectorBridgeTests.setUp
    spot = bridge.CollectorBridgeTests.spot

    def test_filtered_fourth_vote_releases_held_alias(self):
        c = Collector({"contest_cw": True}, clock=lambda: self.now)
        c.engine.core.enable_continuity_trial([])
        self.app.spotter_filter = SimpleNamespace(accept=lambda rx: rx == 'K3C-#')

        def send(receiver, call, freq, minute):
            s = self.spot(receiver + '-#', freq, call)
            s.raw_line = s.raw_line.replace('1200Z', f'120{minute}Z')
            return c.process(self.app, s)

        for i in range(12):
            send(f'DL{i}A', 'PJ2T', 14019.5, 0)
        self.now += 65
        for i in range(3):
            send(f'F{i}A', 'PJ2T', 14019.5, 1)
        self.now += 5
        for rx in ('K1A', 'K2B', 'K3C'):
            self.assertEqual(send(rx, 'PJ4T', 14019.6, 1), [])
        self.assertEqual(c.engine.last_evaluation['reason'], 'trial-alias')
        released = send('K4D', 'PJ4T', 14019.6, 1)
        self.assertEqual([s.spotter for s in released], ['K3C-#'])
