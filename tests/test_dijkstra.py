"""Offline regression tests; no Ryu, Mininet or root access required."""

import unittest

from campus_sdn.controller.network_graph import Graph
from campus_sdn.controller.dijkstra import MinHeap, shortest_path


class MinHeapTests(unittest.TestCase):
    def test_empty_heap(self):
        heap = MinHeap()
        self.assertTrue(heap.is_empty())
        with self.assertRaises(IndexError):
            heap.pop()

    def test_cost_order(self):
        heap = MinHeap()
        entries = [(5, 3), (1, 7), (3, 2), (2, 4)]
        for cost, switch in entries:
            heap.push(cost, switch)
        result = [heap.pop() for _ in entries]
        self.assertEqual(result, sorted(entries))
        self.assertTrue(heap.is_empty())

    def test_equal_cost_uses_smaller_switch_id(self):
        heap = MinHeap()
        for switch in [7, 3, 5]:
            heap.push(1, switch)
        self.assertEqual(
            [heap.pop() for _ in range(3)],
            [(1, 3), (1, 5), (1, 7)],
        )

    def test_push_after_pop(self):
        heap = MinHeap()
        heap.push(4, 2)
        heap.push(2, 3)
        self.assertEqual(heap.pop(), (2, 3))
        heap.push(1, 9)
        self.assertEqual(heap.pop(), (1, 9))
        self.assertEqual(heap.pop(), (4, 2))


class DijkstraTests(unittest.TestCase):
    def setUp(self):
        # Triangle 1--2--3--1; switch 4 is isolated.
        self.graph = Graph()
        for switch in [1, 2, 3, 4]:
            self.graph.add_switch(switch)
        self.graph.add_link(1, 2, 1, 1)
        self.graph.add_link(2, 3, 2, 1)
        self.graph.add_link(1, 3, 2, 2)

    def test_shortest_hop_path(self):
        self.assertEqual(shortest_path(self.graph, 1, 3), [1, 3])

    def test_unreachable_destination(self):
        self.assertEqual(shortest_path(self.graph, 1, 4), [])

    def test_failed_link_avoided_both_directions(self):
        self.graph.set_link_down(1, 3)
        self.assertEqual(shortest_path(self.graph, 1, 3), [1, 2, 3])
        self.assertEqual(shortest_path(self.graph, 3, 1), [3, 2, 1])
        self.graph.set_link_down(2, 3)
        self.assertEqual(shortest_path(self.graph, 1, 3), [])

    def test_custom_directional_weights(self):
        def weight(graph, current, neighbor):
            return 10 if (current, neighbor) == (1, 3) else 1

        self.assertEqual(
            shortest_path(self.graph, 1, 3, weight), [1, 2, 3]
        )
        self.assertEqual(
            shortest_path(self.graph, 3, 1, weight), [3, 1]
        )

    def test_equal_cost_path_is_deterministic(self):
        # Two equal-hop routes: 1--2--4 and 1--3--4.
        # Try both insertion orders to check predictable tie handling.
        links = [(1, 3), (3, 4), (1, 2), (2, 4)]
        for order in [links, list(reversed(links))]:
            graph = Graph()
            for switch in [4, 3, 2, 1]:
                graph.add_switch(switch)
            for a, b in order:
                graph.add_link(a, b, 1, 1)
            self.assertEqual(shortest_path(graph, 1, 4), [1, 2, 4])

    def test_same_source_and_destination(self):
        self.assertEqual(shortest_path(self.graph, 2, 2), [2])

    def test_unknown_endpoints(self):
        self.assertEqual(shortest_path(self.graph, 99, 1), [])
        self.assertEqual(shortest_path(self.graph, 1, 99), [])

    def test_invalid_weights_rejected(self):
        for value in [-1, float("inf"), float("nan")]:
            with self.subTest(value=value):
                def weight(graph, current, neighbor):
                    return value

                with self.assertRaises(ValueError):
                    shortest_path(self.graph, 1, 3, weight)


if __name__ == "__main__":
    unittest.main()
