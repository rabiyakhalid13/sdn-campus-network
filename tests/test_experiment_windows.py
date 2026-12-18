"""Regression checks for PR11 traffic windows and merged timing metadata."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from experiments.run_scenario import read_max_utilization, write_failure_metadata


class ExperimentWindowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stats = self.root / 'stats.csv'

    def traffic(self, name='flow.json', start=100000, seconds=30, fallback=False):
        path = self.root / name
        path.write_text(json.dumps({
            'start': {'timestamp': {'timemillisecs': start, 'timesecs': start // 1000}},
            'end': {('sum' if fallback else 'sum_received'): {'seconds': seconds}}}))
        return path

    def samples(self, rows):
        with self.stats.open('w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['timestamp', 'utilization'])
            w.writerows(rows)

    def test_excludes_preflight_and_post_traffic_peaks(self):
        self.samples([(99, 1), (101, .21), (129, .3), (131, 1)])
        self.assertEqual(read_max_utilization(self.stats, self.traffic()), 30)

    def test_s2_uses_overlap_not_union(self):
        first = self.traffic('first.json', 100000)
        second = self.traffic('second.json', 105000)
        self.samples([(102, 1), (106, .4), (132, .95)])
        self.assertEqual(read_max_utilization(self.stats, first, second), 40)

    def test_milliseconds_take_priority_over_integer_seconds(self):
        self.samples([(100.5, 1), (101, .2)])
        self.assertEqual(read_max_utilization(self.stats, self.traffic(start=100900)), 20)

    def test_udp_sum_fallback(self):
        self.samples([(101, .25)])
        self.assertEqual(read_max_utilization(self.stats, self.traffic(fallback=True)), 25)

    def test_no_samples_in_window_is_explicit_error(self):
        self.samples([(131, 1)])
        with self.assertRaisesRegex(ValueError, 'No controller samples'):
            read_max_utilization(self.stats, self.traffic())

    def test_missing_stats_stays_missing(self):
        self.assertIsNone(read_max_utilization(self.stats, self.traffic()))

    def test_nonoverlapping_transfers_do_not_invent_peak(self):
        self.samples([(101, .25), (141, .3)])
        with self.assertRaises(ValueError):
            read_max_utilization(self.stats, self.traffic('a.json'),
                                 self.traffic('b.json', start=140000))

    def test_both_metadata_formats_preserved(self):
        with patch('experiments.run_scenario.time.time', return_value=100.05), \
             patch('experiments.run_scenario.time.monotonic', return_value=5.05):
            write_failure_metadata(self.root, ('a1', 'd1'), 100.0, 5.0)
        short = json.loads((self.root / 'injection.json').read_text())
        detail = json.loads((self.root / 'failure_injection.json').read_text())
        self.assertEqual(short, {'epoch': 100.0, 'link': ['a1', 'd1']})
        self.assertEqual(detail['request_start_epoch'], short['epoch'])
        self.assertEqual(detail['request_return_epoch'], 100.05)
        self.assertAlmostEqual(detail['request_duration_ms'], 50)
        self.assertEqual(detail['ping_gap_boundary'], 'request_start_epoch')
