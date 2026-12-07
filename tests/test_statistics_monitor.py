
import unittest
from unittest.mock import Mock

from campus_sdn.monitoring.statistics_monitor import (
    StatisticsMonitor
)


class TestStatisticsMonitor(unittest.TestCase):

    def test_multiple_ports(self):

        monitor = StatisticsMonitor()

        # First readings
        monitor.update_port_stats(1, 1, 100000, 0, 10)
        monitor.update_port_stats(1, 2, 200000, 0, 10)
        monitor.update_port_stats(2, 1, 300000, 0, 10)

        # Second readings
        u1 = monitor.update_port_stats(
            1, 1, 600000, 1, 10
        )

        u2 = monitor.update_port_stats(
            1, 2, 1200000, 1, 10
        )

        u3 = monitor.update_port_stats(
            2, 1, 550000, 1, 10
        )

        self.assertAlmostEqual(u1, 0.4)
        self.assertAlmostEqual(u2, 0.8)
        self.assertAlmostEqual(u3, 0.2)

    def test_request_port_stats(self):

        monitor = StatisticsMonitor()

        # Create a mock switch
        datapath = Mock()

        datapath.ofproto.OFPP_ANY = 0xffffffff

        # Create a mock statistics request
        request = Mock()

        datapath.ofproto_parser.OFPPortStatsRequest.return_value = request

        # Call our monitoring method
        monitor.request_port_stats(datapath)

        # Verify that the request was constructed correctly
        datapath.ofproto_parser.OFPPortStatsRequest.assert_called_once_with(
            datapath,
            0,
            datapath.ofproto.OFPP_ANY
        )

        # Verify that the request was sent
        datapath.send_msg.assert_called_once_with(request)

    def test_poll_statistics(self):

        from unittest.mock import patch
        from types import ModuleType
        import sys

        monitor = StatisticsMonitor()

        # Create three mock switches
        datapaths = {
            1: Mock(),
            2: Mock(),
            3: Mock()
        }

        # Create a mock Ryu module
        fake_ryu = ModuleType("ryu")
        fake_lib = ModuleType("ryu.lib")

        fake_lib.hub = Mock()

        # Stop the infinite loop after one cycle
        fake_lib.hub.sleep.side_effect = StopIteration

        with patch.dict(sys.modules, {
            "ryu": fake_ryu,
            "ryu.lib": fake_lib
        }):

            with patch.object(
                monitor, "request_port_stats"
            ) as mock_request:

                with self.assertRaises(StopIteration):
                    monitor.poll_statistics(datapaths)

                # Verify all three switches were polled
                self.assertEqual(mock_request.call_count, 3)

                for datapath in datapaths.values():
                    mock_request.assert_any_call(datapath)

                # Verify the one-second polling interval
                fake_lib.hub.sleep.assert_called_once_with(1)

    def test_process_port_stats_reply(self):

        from unittest.mock import patch

        monitor = StatisticsMonitor()

        # Define the capacity of monitored ports
        port_capacities = {
            (1, 1): 10,
            (1, 2): 20
        }

        # Create a simulated OpenFlow reply
        msg = Mock()
        msg.datapath.id = 1

        # First readings
        msg.body = [
            Mock(port_no=1, tx_bytes=100000),
            Mock(port_no=2, tx_bytes=200000),
            Mock(port_no=3, tx_bytes=300000)
        ]

        with patch(
            "campus_sdn.monitoring.statistics_monitor.time.monotonic",
            return_value=10.0
        ):

            first_results = monitor.process_port_stats_reply(
                msg, port_capacities
            )

        # No utilization available on first reading
        self.assertEqual(first_results, {})

        # Second readings
        msg.body = [
            Mock(port_no=1, tx_bytes=600000),
            Mock(port_no=2, tx_bytes=2200000),
            Mock(port_no=3, tx_bytes=800000)
        ]

        with patch(
            "campus_sdn.monitoring.statistics_monitor.time.monotonic",
            return_value=12.0
        ):

            results = monitor.process_port_stats_reply(
                msg, port_capacities
            )

        # Verify utilization calculations
        self.assertAlmostEqual(results[(1, 1)], 0.2)
        self.assertAlmostEqual(results[(1, 2)], 0.4)

        # Verify unmonitored port is ignored
        self.assertNotIn((1, 3), results)
        self.assertNotIn((1, 3), monitor.previous_stats)

        self.assertEqual(len(results), 2)

    def test_update_graph_utilization(self):

        monitor = StatisticsMonitor()

        graph = Mock()

        results = {
            (1, 2): 0.4,
            (3, 4): 0.7,
            (5, 1): 0.2
        }

        port_to_neighbor = {
            (1, 2): 3,
            (3, 4): 1
        }

        monitor.update_graph_utilization(
            graph,
            results,
            port_to_neighbor
        )

        graph.set_utilization.assert_any_call(
            1, 3, 0.4
        )

        graph.set_utilization.assert_any_call(
            3, 1, 0.7
        )

        self.assertEqual(
            graph.set_utilization.call_count, 2
        )

    def test_reset_statistics(self):

        monitor = StatisticsMonitor()

        monitor.update_port_stats(1, 1, 100000, 0, 10)
        monitor.update_port_stats(1, 2, 200000, 0, 10)
        monitor.update_port_stats(2, 1, 300000, 0, 10)

        monitor.reset_port(1, 1)

        self.assertNotIn((1, 1), monitor.previous_stats)
        self.assertIn((1, 2), monitor.previous_stats)

        monitor.reset_switch(1)

        self.assertNotIn((1, 2), monitor.previous_stats)
        self.assertIn((2, 1), monitor.previous_stats)

        result = monitor.update_port_stats(
            1, 1, 500000, 5, 10
        )

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
