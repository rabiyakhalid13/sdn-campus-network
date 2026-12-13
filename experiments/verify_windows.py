"""Recalculate directional peaks from raw iperf3 and controller records."""
import csv
import json
from pathlib import Path


def peak_window(folder, stats):
    starts, ends = [], []
    for path in folder.glob("iperf_*.json"):
        data = json.loads(path.read_text())
        if data.get("error"):
            raise ValueError(data["error"])
        stamp = data["start"]["timestamp"]
        if "timemillisecs" in stamp:
            start = stamp["timemillisecs"] / 1000
        else:
            # Older iperf3 only records whole seconds.
            start = stamp["timesecs"]
        totals = data["end"]
        receiver = totals.get("sum_received") or totals["sum"]
        starts.append(start)
        ends.append(start + receiver["seconds"])
    # For two flows, count only their concurrent traffic.
    start, end = max(starts), min(ends)
    with stats.open(newline="") as stream:
        samples = [(float(row["timestamp"]), float(row["utilization"]) * 100)
                   for row in csv.DictReader(stream)]
    inside = [value for t, value in samples if start <= t <= end]
    if not inside:
        raise ValueError(f"No samples during {folder.name}")
    late = [t - end for t, value in samples if t > end and value >= 100]
    return dict(start=start, end=end, samples=len(inside), peak_pct=max(inside),
                full_log_pct=max(value for t, value in samples),
                late_100_seconds=min(late) if late else "")


def main():
    results = Path(__file__).resolve().parents[1] / "results"
    raw = results / "raw"
    with (raw / "summary.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    verified = {}
    for row in rows:
        run = row["run_id"]
        if run not in verified:
            folder = raw / run
            expected = 2 if row["scenario"] == "S2" else 1
            if len(list(folder.glob("iperf_*.json"))) != expected:
                raise ValueError(f"Missing traffic evidence for {run}")
            stats = results / "controller_stats" / (run + ".csv")
            verified[run] = dict(run_id=run, **peak_window(folder, stats))
        if abs(verified[run]["peak_pct"] - float(row["max_link_utilization_pct"])) > 1e-6:
            raise ValueError(f"Published peak differs for {run}")
    output = results / "supplemental" / "windows.csv"
    output.parent.mkdir(exist_ok=True)
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(next(iter(verified.values()))))
        writer.writeheader()
        writer.writerows(verified.values())
    print(f"Verified {len(verified)} runs and {len(rows)} flow rows. See {output}")


if __name__ == "__main__":
    main()
