"""Offline message-construction tests, NOT a Mininet/OpenFlow switch test.

Run beside flow_manager.py: python3 -m unittest -v test_flow_manager.py
Only standard-library modules are required.
"""
import unittest
from types import SimpleNamespace
from flow_manager import FlowManager


class FakeParser:
    def __getattr__(self, name):
        def message(*args, **kwargs):
            return SimpleNamespace(kind=name, args=args, **kwargs)
        return message


class FakeDatapath:
    def __init__(self, switch, log):
        self.id = switch
        self.log = log
        self.ofproto_parser = FakeParser()
        self.ofproto = SimpleNamespace(
            OFPIT_APPLY_ACTIONS=4, OFPFC_ADD=0, OFPFF_SEND_FLOW_REM=1,
            OFPTT_ALL=255, OFPFC_DELETE=3, OFPP_ANY=0xFFFFFFFF,
            OFPG_ANY=0xFFFFFFFF,
        )

    def send_msg(self, message):
        self.log.append((self.id, message))


class ExampleGraph:
    """Minimal fixture with the same link/port interface as the learning Graph."""
    def __init__(self):
        self.links = [
            SimpleNamespace(switch1=1, switch2=2, up=True),
            SimpleNamespace(switch1=2, switch2=3, up=True),
            SimpleNamespace(switch1=1, switch2=3, up=True),
        ]
        self.ports = {(1, 2): 11, (2, 1): 21, (2, 3): 22,
                      (3, 2): 31, (1, 3): 12, (3, 1): 32}

    def port_towards(self, a, b):
        return self.ports.get((a, b))


class FlowManagerTests(unittest.TestCase):
    def setUp(self):
        self.log = []
        self.graph = ExampleGraph()
        self.datapaths = {s: FakeDatapath(s, self.log) for s in [1, 2, 3]}
        self.manager = FlowManager(self.graph, self.datapaths)
        self.source = '00:00:00:00:00:01'
        self.destination = '00:00:00:00:00:02'

    def install(self, forward=None, reverse=None):
        return self.manager.install_bidirectional(
            forward if forward is not None else [1, 2, 3],
            reverse if reverse is not None else [3, 2, 1],
            self.source, self.destination, 1, 2,
        )

    def test_destination_to_source_order_both_directions(self):
        self.install()
        self.assertEqual([s for s, _ in self.log], [3, 2, 1, 1, 2, 3])

    def test_ports_timeouts_matches_and_removed_flag(self):
        cookies = self.install()
        self.assertEqual(len(set(cookies)), 2)
        ports = [m.instructions[0].args[1][0].args[0] for _, m in self.log]
        self.assertEqual(ports, [2, 22, 11, 1, 21, 31])
        for _, rule in self.log:
            self.assertEqual(rule.idle_timeout, 30)
            self.assertEqual(rule.flags, 1)
            self.assertEqual(rule.match.eth_type, 0x0800)
        self.assertEqual(self.log[0][1].match.eth_dst, self.destination)
        self.assertEqual(self.log[3][1].match.eth_dst, self.source)

    def test_reverse_can_use_a_different_route(self):
        self.install(reverse=[3, 1])
        self.assertEqual([s for s, _ in self.log], [3, 2, 1, 1, 3])

    def test_link_lookup_is_physical_and_returns_copies(self):
        self.install()
        records = self.manager.lookup_flows_on_link(2, 1)
        self.assertEqual(len(records), 2)
        records[0]['remaining_switches'].clear()
        self.assertTrue(self.manager.records[records[0]['cookie']]['remaining_switches'])
        self.assertEqual(self.manager.lookup_flows_on_link(7, 8), [])

    def test_down_link_rejected_before_sending(self):
        self.graph.links[0].up = False
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(self.log, [])
        self.assertEqual(self.manager.records, {})

    def test_disconnected_switch_rejected(self):
        del self.datapaths[2]
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(self.log, [])

    def test_loop_empty_and_mismatched_endpoints_rejected(self):
        for forward, reverse in [([], [3, 1]), ([1, 2, 1, 3], [3, 1]),
                                 ([1, 2], [3, 1])]:
            with self.assertRaises(ValueError):
                self.install(forward, reverse)
        self.assertEqual(self.log, [])

    def test_flow_removed_retires_remaining_direction_rules(self):
        forward_cookie, reverse_cookie = self.install()
        self.log.clear()
        self.manager.handle_flow_removed(2, forward_cookie)
        self.assertNotIn(forward_cookie, self.manager.records)
        self.assertIn(reverse_cookie, self.manager.records)
        self.assertEqual({s for s, _ in self.log}, {1, 3})
        self.assertTrue(all(m.command == 3 for _, m in self.log))
        # A later duplicate removal notification is harmless.
        self.manager.handle_flow_removed(1, forward_cookie)

    def test_single_switch_route(self):
        self.install([1], [1])
        self.assertEqual([s for s, _ in self.log], [1, 1])

    def test_host_invalidation_and_pair_replacement(self):
        old = self.install()
        new = self.install()
        self.assertTrue(set(old).isdisjoint(new))
        self.assertEqual(set(self.manager.records), set(new))
        self.manager.invalidate_host(self.source)
        self.assertEqual(self.manager.records, {})

    def test_switch_invalidation(self):
        self.install()
        self.manager.invalidate_switch(2)
        self.assertEqual(self.manager.records, {})


if __name__ == '__main__':
    unittest.main()
