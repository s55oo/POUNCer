"""Preserve per-output confidence metadata when updating displayed spots."""
import unittest

from tests import test_merge_served as bridge
from tests.test_collector_spot_processing import line


class ConfidenceReviewTests(unittest.TestCase):
    setUp = bridge.CollectorBridgeTests.setUp
    spot = bridge.CollectorBridgeTests.spot

    def test_corrected_and_backed_scores_survive_refresh(self):
        c = self.collector
        c.process(self.app, self.spot(call='S53M'))
        for basis, expected in [('input', 20), ('gocluster', 25)]:
            row = c._convert(self.spot(call='S53MM'), line('S53M'), {'frequency_basis': basis})
            self.assertEqual(row.confidence, expected)
            self.app.spots = {row.key: row}
            c.refresh(self.app, 'S53M', 14020)
            self.assertEqual(row.confidence, expected)

    def test_invalid_times_cannot_increase_confidence(self):
        c = self.collector
        row = c.process(self.app, self.spot())[0]
        self.app.spots = {row.key: row}
        for stamp in ('1000Z', '1400Z'):
            other = self.spot('B1BBB-#')
            other.raw_line = other.raw_line.replace('1200Z', stamp)
            self.assertEqual(c.process(self.app, other), [])
            self.assertEqual((row.confidence, row.receivers), (35, 1))
