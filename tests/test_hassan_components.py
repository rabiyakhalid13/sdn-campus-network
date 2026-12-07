"""Offline tests for Hassan's topology and experiment components."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from campus_sdn.topology.config import HOSTS, SWITCHES, SWITCH_LINKS
from campus_sdn.topology.validation import make_graph, path_exists_without_edges
from experiments.run_scenario import parse_iperf, parse_ping


class TopologyTests(unittest.TestCase):
    def test_required_node_and_link_counts(self):
        self.assertEqual(len(SWITCHES), 10)
        self.assertEqual(len(HOSTS), 8)
        self.assertEqual(len(SWITCH_LINKS), 17)

    def test_inter_access_hosts_are_reachable(self):
        graph = make_graph()
        self.assertTrue(path_exists_without_edges(graph, "h1", "h5", set()))

    def test_two_example_paths_are_link_disjoint(self):
        path_one = ["a1", "d1", "c1", "d3", "a3"]
        path_two = ["a1", "d2", "c2", "d4", "a3"]
        edges_one = {tuple(sorted((a, b))) for a, b in zip(path_one, path_one[1:])}
        edges_two = {tuple(sorted((a, b))) for a, b in zip(path_two, path_two[1:])}
        self.assertTrue(edges_one.isdisjoint(edges_two))


class ResultParserTests(unittest.TestCase):
    def test_parse_iperf_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "iperf.json"
            path.write_text(json.dumps({
                "intervals": [{"sum": {"end": 1, "bits_per_second": 2000000}}],
                "end": {"sum_received": {"bits_per_second": 1900000, "lost_percent": 0.5}},
            }), encoding="utf-8")
            result = parse_iperf(path)
            self.assertAlmostEqual(result["throughput_mbps"], 1.9)
            self.assertAlmostEqual(result["packet_loss_pct"], 0.5)
            self.assertEqual(len(result["intervals"]), 1)

    def test_parse_ping_recovery_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ping.txt"
            path.write_text(
                "[100.000] 64 bytes from 10.0.0.5: icmp_seq=1 ttl=64 time=1.0 ms\n"
                "[100.020] 64 bytes from 10.0.0.5: icmp_seq=2 ttl=64 time=1.2 ms\n"
                "2 packets transmitted, 2 received, 0% packet loss\n",
                encoding="utf-8",
            )
            result = parse_ping(path, failure_epoch=100.01)
            self.assertAlmostEqual(result["mean_rtt_ms"], 1.1)
            self.assertAlmostEqual(result["recovery_time_ms"], 20.0)


if __name__ == "__main__":
    unittest.main()
