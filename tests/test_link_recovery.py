"""Controller-level recovery tests with simulated switch connections."""
import logging
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from campus_sdn.controller.flow_manager import FlowManager
from campus_sdn.controller.host_tracker import HostTracker
from campus_sdn.controller.network_graph import Graph
from campus_sdn.monitoring.dashboard import TerminalDashboard
from campus_sdn.monitoring.statistics_monitor import StatisticsMonitor

try:
    from campus_sdn.controller.ryu_controller import CampusController
except ModuleNotFoundError as error:
    if error.name != "ryu":
        raise
    CampusController = None


@unittest.skipIf(CampusController is None, "Ryu controller runtime unavailable")
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        c = self.controller = object.__new__(CampusController)
        c.dashboard = TerminalDashboard()
        c.graph = Graph()
        c.datapaths = {}
        for switch in (1, 2, 3):
            c.graph.add_switch(switch)
            dp = Mock()
            dp.id = switch
            dp.ofproto.OFPP_MAX = 1000
            dp.ofproto_parser.OFPBarrierRequest.side_effect = lambda dp: SimpleNamespace(xid=0)
            dp.set_xid.side_effect = lambda request, dp=dp: setattr(
                request, "xid", dp.set_xid.call_count)
            c.datapaths[switch] = dp
        for a, b in ((1, 2), (1, 3), (2, 3)):
            c.graph.add_link(a, b, b, a)
        c.host_counts = {1: 1, 2: 1}
        c.port_inventory = {1: {10: False}, 2: {10: False}}
        c.down_ports = set()
        c.hosts = HostTracker()
        self.a, self.b = "00:00:00:00:00:01", "00:00:00:00:00:02"
        c.hosts.learn(self.a, 1, 10)
        c.hosts.learn(self.b, 2, 10)
        c.flows = FlowManager(c.graph, c.datapaths)
        c.stats_monitor = StatisticsMonitor()
        c.logger = logging.getLogger(__name__)
        c.weight_fn = None
        c.pending, c.barriers, c.next_job = {}, {}, 0
        c._release_packet = Mock()
        c._install_host_pair(self.a, self.b, 1, b"packet")

    def acknowledge(self):
        c = self.controller
        for switch, xid in list(c.barriers):
            msg = SimpleNamespace(datapath=c.datapaths[switch], xid=xid)
            c.barrier_reply(SimpleNamespace(msg=msg))

    def test_established_pair_recovers_without_packet_in(self):
        c = self.controller
        self.acknowledge()
        c._release_packet.assert_called_once()
        c._release_packet.reset_mock()
        c.handle_link_failure(1, 2)
        routes = {r["path"] for r in c.flows.records.values()}
        self.assertEqual(routes, {(1, 3, 2), (2, 3, 1)})
        cookies = set(c.flows.records)
        self.assertEqual(c.handle_link_failure(2, 1), [])
        self.assertEqual(set(c.flows.records), cookies)
        self.acknowledge()
        self.assertFalse(c.pending)
        self.assertEqual(sum("Link " in event for event in c.dashboard.events), 1)
        self.assertIn("Recovery confirmed", c.dashboard.events[-1])
        c._release_packet.assert_not_called()

    def test_dashboard_tracks_failure_confirmation_and_rediscovery(self):
        c = self.controller
        c.expected_links = [(1, 2), (1, 3), (2, 3)]
        c.policy_name = "hop_count"
        c.discovery_complete = True
        c._refresh_ports = Mock()
        link = SimpleNamespace(src=SimpleNamespace(dpid=1, port_no=2),
                               dst=SimpleNamespace(dpid=2, port_no=1))
        event = SimpleNamespace(link=link)

        self.acknowledge()
        c.set_utilization(1, 2, 0.25)
        self.assertIn("25.0% / --", c.dashboard.render(c))
        c.link_delete(event)
        during = c.dashboard.render(c)
        self.assertIn("Link c1 -- c2 down", during)
        self.assertIn(f"pending  {self.a} -> {self.b}  c1 -> d1 -> c2", during)
        self.assertNotIn("Recovery confirmed", during)

        self.acknowledge()
        after = c.dashboard.render(c)
        self.assertIn(f"active   {self.a} -> {self.b}  c1 -> d1 -> c2", after)
        self.assertIn("Recovery confirmed", after)
        c.link_add(event)
        c.link_add(event)
        restored = c.dashboard.render(c)
        self.assertEqual(restored.count("Link c1 -- c2 restored"), 1)
        self.assertNotIn("25.0%", restored)
        self.assertRegex(restored, r"c1:2 -- c2:1 +up +-- / --")

    def test_partition_during_installation_cleans_pending_routes(self):
        c = self.controller
        c.graph.set_link_down(1, 3)
        c.handle_link_failure(1, 2)
        self.assertFalse(c.flows.records)
        self.assertFalse(c.barriers)
        self.assertFalse(c.pending)
        c._release_packet.assert_not_called()

    def recovery_events(self, messages):
        import json
        return [json.loads(line.split("RECOVERY_EVENT ", 1)[1])
                for line in messages if "RECOVERY_EVENT " in line]

    def test_timing_is_deduplicated_and_waits_for_all_barriers(self):
        c = self.controller
        self.acknowledge()
        with self.assertLogs(c.logger, level="INFO") as capture:
            c.handle_link_failure(1, 2, "PortStatus")
            c.handle_link_failure(2, 1, "LinkDelete")
            self.assertEqual([x["event"] for x in self.recovery_events(capture.output)],
                             ["detected"])
            self.acknowledge()
        events = self.recovery_events(capture.output)
        self.assertEqual([x["event"] for x in events], ["detected", "confirmed"])
        self.assertEqual(events[0]["recovery_id"], events[1]["recovery_id"])
        self.assertEqual(events[0]["source"], "PortStatus")
        self.assertEqual(events[0]["affected_directions"], 2)
        self.assertGreaterEqual(events[1]["elapsed_ms"], 0)
        self.assertGreaterEqual(events[1]["epoch"], events[1]["detected_epoch"])

    def test_partition_logs_no_route_not_confirmation(self):
        c = self.controller
        self.acknowledge()
        c.graph.set_link_down(1, 3)
        with self.assertLogs(c.logger, level="INFO") as capture:
            c.handle_link_failure(1, 2)
        self.assertEqual([x["event"] for x in self.recovery_events(capture.output)],
                         ["detected", "no_route"])

    def test_unaffected_failure_has_no_repair_time(self):
        c = self.controller
        self.acknowledge()
        with self.assertLogs(c.logger, level="INFO") as capture:
            c.handle_link_failure(1, 3)
        self.assertEqual([x["event"] for x in self.recovery_events(capture.output)],
                         ["detected", "unaffected"])

    def test_failed_installation_is_not_timed_as_success(self):
        c = self.controller
        self.acknowledge()
        with self.assertLogs(c.logger, level="INFO") as capture:
            c.handle_link_failure(1, 2)
            for job_id in list(c.pending):
                c._finish_job(job_id, False)
        self.assertEqual([x["event"] for x in self.recovery_events(capture.output)],
                         ["detected", "cancelled"])
