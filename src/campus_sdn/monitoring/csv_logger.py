
import csv
from pathlib import Path


class CSVLogger:

    def __init__(self, file_path):

        self.file_path = Path(file_path)

        # Create the output directory if it does not exist
        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # Write the header if the file is new or empty
        if not self.file_path.exists() or self.file_path.stat().st_size == 0:

            with open(self.file_path, "w", newline="") as file:

                writer = csv.writer(file)

                writer.writerow([
                    "timestamp",
                    "src_switch",
                    "src_port",
                    "dst_switch",
                    "dst_port",
                    "utilization"
                ])

    def log_utilization(
        self,
        timestamp,
        src_switch,
        src_port,
        dst_switch,
        dst_port,
        utilization
    ):

        with open(self.file_path, "a", newline="") as file:

            writer = csv.writer(file)

            writer.writerow([
                timestamp,
                src_switch,
                src_port,
                dst_switch,
                dst_port,
                utilization
            ])


if __name__ == "__main__":

    logger = CSVLogger("results/test_utilization.csv")

    logger.log_utilization(1.0, 1, 2, 3, 4, 0.4)
    logger.log_utilization(2.0, 1, 2, 3, 4, 0.7)
    logger.log_utilization(3.0, 3, 4, 1, 2, 0.2)

    print("Utilization data saved successfully.")
