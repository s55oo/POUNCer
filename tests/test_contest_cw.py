"""CW quality decisions based on the 19–20 December 2026 9A replay."""
import tempfile
import time
import types
import unittest
from pathlib import Path

from pouncer import settings
from pouncer.collector import Collector
from pouncer.config import Config, load_config
from pouncer.rbn import parse_spot
from pouncer.spot_processing import SpotProcessor


class ContestTests(unittest.TestCase):
    def setUp(self):
        self.now = 1797746880  # 06:08 UTC
        self.engine = SpotProcessor(clock=lambda: self.now)

    def send(self, call, rx, freq=7030, source='rbn', stamp=None, **options):
        stamp = stamp or time.strftime('%H%MZ', time.gmtime(self.now))
        wire = f'DX de {rx}-#: {freq} {call} CW 18 dB 35 WPM CQ {stamp}'.encode()
        return self.engine.process(source, 'rbn', wire, **options)

    def run_on(self, call, n, freq=7030):
        for i in range(n):
            self.send(call, f'DL{i}A', freq)

    def test_tk0c_pair_against_live_es9c(self):
        self.run_on('ES9C', 58)
        self.now += 7
        self.assertFalse(self.send('TK0C', 'EA8/DF4UE', 7030.1))
        self.now += 21
        self.send('ES9C', 'G4ZFE')
        self.now += 4
        self.assertFalse(self.send('TK0C', 'GM0UDL'))
        decision = self.engine.last_evaluation
        self.assertEqual((decision['occupant'], decision['occupant_support']), ('ES9C', 59))
        self.assertEqual((decision['support'], decision['required']), (2, 5))
        self.assertNotIn(('40M', 'CW', 'TK0C'), self.engine.repeats)

    def test_busy_contest_cannot_evict_cw_with_general_cache(self):
        self.engine = SpotProcessor({'max_entries': 3, 'cw_max_entries': 12}, clock=lambda: self.now)
        self.run_on('ES9C', 5, 3538)
        self.run_on('W1AW', 5, 21020)
        self.assertFalse(self.send('TK0C', 'MM0ZBH', 3538.1))
        self.assertFalse(self.send('TK0C', 'ON6URE-1', 3537.9))
        self.assertEqual(self.engine.last_evaluation['occupant'], 'ES9C')
        self.assertEqual(len(self.engine.measurements), 3)
        self.run_on('JA1ABC', 12, 14020)
        self.assertEqual(len(self.engine.cw_reports), 12)
        self.assertFalse(self.engine.cw_reports.keys_for('identity', ('ES9C', '80M', 'CW')))

    def test_s53r_takes_over_then_s53m_returns(self):
        for contest in (False, True):
            self.engine = SpotProcessor({'contest_cw': contest}, clock=lambda: self.now)
            self.run_on('S53M', 14, 14012)
            self.now += 80
            self.assertFalse(self.send('S53R', 'RK3TD-2', 14012.1))
            self.now += 1
            self.assertIn(b' S53R ', self.send('S53R', 'CT1EYQ', 14012)[0])
            self.run_on('S53R', 40, 14012)
            self.now += 105
            self.assertFalse(self.send('S53M', 'G4ZFE', 14012))
            self.assertIn(b' S53M ', self.send('S53M', 'W1NT', 14012)[0])

    def test_caller_needs_more_support_during_a_live_run(self):
        for receivers, required in ((4, 2), (5, 3), (15, 3), (16, 4), (30, 4), (31, 5)):
            self.engine = SpotProcessor(clock=lambda: self.now)
            self.run_on('S53M', receivers, 14013)
            for i in range(required - 1):
                self.assertFalse(self.send('F6DCQ', f'K{i}A', 14013))
            self.assertEqual(self.engine.last_evaluation['required'], required)
            self.assertFalse(self.send('F6DCQ', 'K0A-2', 14013, source='mirror'))
            self.assertTrue(self.send('F6DCQ', 'W1NT', 14013))

    def test_delayed_wire_copy_cannot_wake_a_quiet_runner(self):
        self.run_on('S53M', 16)
        self.now += 125
        self.send('S53M', 'W1NT', stamp='0608Z')
        self.assertFalse(self.send('S53R', 'CT1EYQ'))
        self.assertTrue(self.send('S53R', 'G4ZFE'))

    def test_no_pooling_unrelated_calls_or_opposite_edges(self):
        self.run_on('S53M', 3, 7029.9)
        self.run_on('S53R', 3, 7030.1)
        for i in range(3):
            self.send('S53M', f'G{i}B', 7030.1)
        self.assertFalse(self.send('F6DCQ', 'G4ZFE'))
        self.assertEqual(self.engine.last_evaluation['occupant_support'], 3)
        self.assertTrue(self.send('F6DCQ', 'W1NT'))

    def test_clear_frequency_weak_run_and_replay(self):
        self.engine.config['contest_cw'] = True
        self.assertFalse(self.send('JA1ABC', 'K1A'))
        self.assertFalse(self.send('JA1ABC', 'K1A-2', source='mirror'))
        self.assertFalse(self.send('JA1ABC', 'K2B', replay=True))
        self.assertEqual(self.engine.last_evaluation['reason'], 'cw-awaiting-confirmation')
        self.now += 89
        self.assertFalse(self.send('JA1ABC', 'K1A'))
        self.now += 1
        self.assertTrue(self.send('JA1ABC', 'K1A', 7030.1))

    def test_history_does_not_survive_reset_or_expiry(self):
        self.engine.config['contest_cw'] = True
        self.assertFalse(self.send('JA1ABC', 'K1A'))
        self.engine.reset_source('rbn')
        self.now += 100
        self.assertFalse(self.send('JA1ABC', 'K1A'))
        self.now += 900
        self.engine.snapshot()
        self.assertFalse(self.engine.cw_history)

    def test_contest_discovery_limits_and_unknown_time(self):
        self.engine.config['contest_cw'] = True
        self.assertFalse(self.send('JA1ABC', 'K1A', stamp='undated'))
        self.assertFalse(self.send('JA1ABC', 'K2B'))
        self.assertFalse(self.send('JA1ABC', 'K3C', 7030.301))
        self.now += 120
        self.assertFalse(self.send('JA1ABC', 'K4D', 7030.15))
        self.assertTrue(self.send('JA1ABC', 'K5E', 7030.45))

    def test_hopper_can_settle_and_qualify_with_one_receiver(self):
        self.engine.config['contest_cw'] = True
        for freq in (7010, 7020, 7030, 7040):
            self.assertFalse(self.send('JA1ABC', 'K1A', freq))
            self.now += 10
        self.assertEqual(self.engine.last_evaluation['reason'], 'cw-hopping')
        self.now += 100
        self.assertTrue(self.send('JA1ABC', 'K1A', 7040))

    def test_live_toggle_keeps_repeat_window_and_merge_off_bypasses(self):
        app = types.SimpleNamespace(cfg=Config())
        collector = Collector(clock=lambda: self.now)
        def send(call):
            spot = parse_spot(f'DX de K1A-#: 7030 {call} CW 18 dB 35 WPM CQ 0608Z')
            spot.received = self.now
            return collector.process(app, spot)
        self.assertTrue(send('JA1ABC'))
        app.cfg.cluster_contest_cw = True
        self.assertFalse(send('JA1ABC'))
        self.assertEqual(collector.engine.last_evaluation['reason'], 'repeat')
        self.assertFalse(send('JA2ABC'))
        self.assertTrue(collector.engine.cw_history)
        app.cfg.cluster_contest_cw = False
        self.assertTrue(send('JA2ABC'))
        self.assertFalse(collector.engine.cw_history)
        app.cfg.cluster_contest_cw = True
        app.cfg.cluster_merge = False
        self.assertTrue(send('JA3ABC'))

    def test_hopper_and_revisit_are_band_specific(self):
        self.engine.config['contest_cw'] = True
        for freq in (7010, 7020, 7030, 7040):
            self.assertFalse(self.send('JA1ABC', 'K1A', freq))
            self.assertEqual(bool(self.send('JA1ABC', 'K2B', freq)), freq != 7040)
            self.now += 10
        self.assertEqual(self.engine.last_evaluation['reason'], 'cw-hopping')
        self.assertFalse(self.send('JA1ABC', 'K1A', 14020))
        self.assertTrue(self.send('JA1ABC', 'K2B', 14020))
        self.assertFalse(self.send('JA1ABC', 'K1A', 7010))
        self.assertTrue(self.send('JA1ABC', 'K2B', 7010))

    def test_settings_and_filtered_confirmation_on_move(self):
        from pouncer.app import PouncerApp
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'config.ini'
            path.write_text('[spot_processing]\ncw_max_entries = 8192\n')
            cfg = load_config(str(path))
            self.assertFalse(cfg.cluster_contest_cw)
            self.assertTrue(settings.save(cfg, str(path), 'cluster.contest_cw', 'true')['ok'])
            cfg = load_config(str(path))
        app = types.SimpleNamespace(cfg=cfg, spotter_filter=types.SimpleNamespace(
            accept=lambda rx: rx.startswith('K1')))
        collector = Collector(PouncerApp._collector_policy(app), clock=lambda: self.now)
        self.assertEqual(collector.engine.cw_reports.limit, 8192)
        for freq in (7010, 7020):
            for rx in ('K1A', 'K2B'):
                spot = parse_spot(f'DX de {rx}-#: {freq} JA1ABC CW 18 dB 35 WPM CQ 0608Z')
                spot.received = self.now
                out = collector.process(app, spot)
                self.assertEqual([s.spotter for s in out], [] if rx == 'K1A' else ['K1A-#'])
