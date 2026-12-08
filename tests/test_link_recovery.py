"""Controller-level recovery tests with simulated switch connections."""
import logging
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from campus_sdn.controller.flow_manager import FlowManager
from campus_sdn.controller.host_tracker import HostTracker
from campus_sdn.controller.network_graph import Graph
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
        c._release_packet.assert_not_called()

    def test_partition_during_installation_cleans_pending_routes(self):
        c = self.controller
        c.graph.set_link_down(1, 3)
        c.handle_link_failure(1, 2)
        self.assertFalse(c.flows.records)
        self.assertFalse(c.barriers)
        self.assertFalse(c.pending)
        c._release_packet.assert_not_called()
