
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


if __name__ == "__main__":
    unittest.main()
