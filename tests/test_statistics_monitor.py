
import unittest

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

        # Verify the results
        self.assertAlmostEqual(u1, 0.4)
        self.assertAlmostEqual(u2, 0.8)
        self.assertAlmostEqual(u3, 0.2)


if __name__ == "__main__":
    unittest.main()
