
import unittest
import csv
import tempfile

from pathlib import Path

from campus_sdn.monitoring.csv_logger import CSVLogger


class TestCSVLogger(unittest.TestCase):

    def test_csv_logging(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            file_path = Path(temp_dir) / "utilization.csv"

            logger = CSVLogger(file_path)

            logger.log_utilization(1.0, 1, 2, 3, 4, 0.4)
            logger.log_utilization(2.0, 3, 4, 1, 2, 0.7)

            # Verify the file exists
            self.assertTrue(file_path.exists())

            # Read the CSV file
            with open(file_path, "r", newline="") as file:

                rows = list(csv.reader(file))

            # Verify the header
            self.assertEqual(rows[0], [
                "timestamp",
                "src_switch",
                "src_port",
                "dst_switch",
                "dst_port",
                "utilization"
            ])

            # Verify the first measurement
            self.assertEqual(rows[1], [
                "1.0", "1", "2", "3", "4", "0.4"
            ])

            # Verify the second measurement
            self.assertEqual(rows[2], [
                "2.0", "3", "4", "1", "2", "0.7"
            ])

            # One header and two measurements
            self.assertEqual(len(rows), 3)

    def test_existing_file(self):

        with tempfile.TemporaryDirectory() as temp_dir:

            file_path = Path(temp_dir) / "utilization.csv"

            logger1 = CSVLogger(file_path)
            logger1.log_utilization(1.0, 1, 2, 3, 4, 0.4)

            logger2 = CSVLogger(file_path)
            logger2.log_utilization(2.0, 1, 2, 3, 4, 0.6)

            with open(file_path, "r", newline="") as file:

                rows = list(csv.reader(file))

            # Verify no duplicate header or lost measurement
            self.assertEqual(len(rows), 3)

            self.assertEqual(rows[0][0], "timestamp")
            self.assertEqual(rows[1][-1], "0.4")
            self.assertEqual(rows[2][-1], "0.6")


if __name__ == "__main__":
    unittest.main()
