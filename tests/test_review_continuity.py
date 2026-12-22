"""Exercise the revised CW policy through the desktop admission bridge."""
from types import SimpleNamespace
import unittest

from pouncer.collector import Collector
from tests import test_merge_served as bridge


class ContinuityBridgeTests(unittest.TestCase):
    setUp = bridge.CollectorBridgeTests.setUp
    spot = bridge.CollectorBridgeTests.spot

    def test_filtered_fourth_vote_releases_held_alias(self):
        c = Collector({"contest_cw": True}, clock=lambda: self.now)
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
        self.assertEqual(c.engine.last_evaluation['reason'], 'cw-alias')
        released = send('K4D', 'PJ4T', 14019.6, 1)
        self.assertEqual([s.spotter for s in released], ['K3C-#'])

    def test_only_live_same_band_continuity_relaxes_the_extra_hold(self):
        from tests.test_collector_spot_processing import START, line
        from pouncer.native import SpotProcessor

        for enabled, prior, release in (
                (False, [], True),
                (True, [], False),
                (True, [7013.3], False),
                (True, [7013.3, 7013.2], True),
                (True, [14013.1, 7013.2], False),
                (True, [7013.3, 7013.2, 7014.2], False)):
            with self.subTest(enabled=enabled, prior=prior):
                engine = SpotProcessor({"contest_cw": enabled}, clock=lambda: START + elapsed)

                def send(at, call, freq, rx):
                    nonlocal elapsed
                    elapsed = at
                    wire = line(call, freq, rx + '-#', stamp=f'12{at // 60:02}Z')
                    return engine.process('rbn', 'rbn', wire)

                elapsed = 0
                for i, freq in enumerate(prior):
                    send(i * 60, 'S53M', freq, 'Z1Z')
                for i in range(12):
                    send(270, 'S53X', 7013.1, f'DL{i}A')
                for rx in ('K1A', 'K2B', 'K3C'):
                    out = send(280, 'S53M', 7013.1, rx)
                self.assertEqual(bool(out), release)
                if release:
                    self.assertIn(b'S53M', out[0])
                else:
                    self.assertEqual(engine.last_evaluation['reason'], 'cw-alias')
