import time
import unittest
from types import SimpleNamespace

from campus_sdn.controller.network_graph import Graph
from campus_sdn.monitoring.dashboard import TerminalDashboard


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.dashboard = TerminalDashboard()
        graph = Graph()
        for switch in (1, 2, 3):
            graph.add_switch(switch)
        graph.add_link(2, 1, 7, 9)
        self.controller = SimpleNamespace(
            graph=graph, policy_name="hop_count", datapaths={1: object()},
            expected_links=[(1, 2), (1, 3)], flows=SimpleNamespace(records={}),
            pending={},
        )

    def test_directional_samples_and_missing_data(self):
        c = self.controller
        c.graph.util[(1, 2)] = 0.52
        self.dashboard.sample_times[(1, 2)] = time.monotonic()
        output = self.dashboard.render(c)
        for label in ("c1=up", "c2=offline", "c1:9 -- c2:7", "52.0% / --",
                      "c1 -- d1  awaiting discovery", "No routes installed"):
            self.assertIn(label, output)
        self.dashboard.sample_times[(1, 2)] -= 6
        self.assertIn("stale / --", self.dashboard.render(c))
        self.dashboard.link_event(2, 1, "down")
        c.graph.set_link_down(2, 1)
        self.assertFalse(self.dashboard.sample_times)
        self.assertIn("-- / --", self.dashboard.render(c))

    def test_pending_and_active_routes_and_recent_events(self):
        c = self.controller
        c.flows.records[8] = dict(source_mac="A", destination_mac="B", path=[2, 1])
        c.pending[1] = {"cookies": [8]}
        self.assertIn("pending  A -> B  c2 -> c1", self.dashboard.render(c))
        c.pending.clear()
        for i in range(12):
            self.dashboard.event(f"event-{i:02}")
        output = self.dashboard.render(c)
        self.assertIn("active   A -> B  c2 -> c1", output)
        self.assertIn("event-11", output)
        self.assertNotIn("event-01", output)
