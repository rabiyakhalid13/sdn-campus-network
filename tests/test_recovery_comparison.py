"""Offline tests: compare real-shaped log records without inventing measurements."""
import json
import tempfile
import unittest
from pathlib import Path
from experiments.compare_recovery import comparison_rows


class RecoveryComparisonTests(unittest.TestCase):
    def make_run(self, folder, event):
        folder = Path(folder)
        (folder / 'failure_injection.json').write_text(json.dumps({
            'request_start_epoch': 100.0, 'request_return_epoch': 100.01}))
        (folder / 'ping_h1_h5.txt').write_text(
            '[99.99] 64 bytes from x: icmp_seq=1 ttl=64 time=1 ms\n'
            '[100.03] 64 bytes from x: icmp_seq=2 ttl=64 time=2 ms\n')
        record = {'recovery_id': 'example', 'detected_epoch': 100.005,
                  'event': event, 'elapsed_ms': 12.5, 'pair': ['a', 'b']}
        (folder / 'controller.log').write_text('RECOVERY_EVENT ' + json.dumps(record))
        return folder

    def test_confirmed_time_and_ping_gap_remain_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            row = list(comparison_rows(self.make_run(folder, 'confirmed')))[0]
            self.assertEqual(row['controller_detection_to_barrier_ms'], 12.5)
            self.assertAlmostEqual(row['ping_reply_gap_ms'], 40)

    def test_unaffected_is_not_reported_as_zero_ms_repair(self):
        with tempfile.TemporaryDirectory() as folder:
            row = list(comparison_rows(self.make_run(folder, 'unaffected')))[0]
            self.assertEqual(row['controller_detection_to_barrier_ms'], '')

    def test_no_record_remains_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.make_run(folder, 'confirmed')
            (path / 'controller.log').write_text('historical log with no timing record')
            row = list(comparison_rows(path))[0]
            self.assertEqual(row['status'], 'no_completed_controller_record')
            self.assertEqual(row['controller_detection_to_barrier_ms'], '')
