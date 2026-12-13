"""Checks used only by the separately labelled S2 and S3 trials."""
import csv
import json
import time

from campus_sdn.topology.config import DPIDS


def events(folder):
    return [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]


def active_routes(folder):
    for entry in reversed(events(folder)):
        if "h1-h5" in entry.get("routes", {}):
            return entry["routes"]
    raise RuntimeError("No confirmed h1-h5 route")


def load_check(folder, stats, started):
    route = active_routes(folder)["h1-h5"]
    edge = [int(DPIDS[name], 16) for name in route[:2]]
    with stats.open() as stream:
        valid = [row for row in csv.DictReader(stream)
                 if [int(row["src_switch"]), int(row["dst_switch"])] == edge
                 and float(row["timestamp"]) >= started + 1]
    if (len(valid) < 2 or time.time() - float(valid[-1]["timestamp"]) > 2
            or any(float(row["utilization"]) < 0.5 for row in valid[-2:])):
        raise RuntimeError("Need two recent busy samples on the first uplink")
    print("First route and two samples:", route, valid[-2:], flush=True)


def check_second(folder, started):
    fresh = [entry for entry in events(folder)
             if entry["timestamp"] >= started and entry["event"] == "install"
             and "h2-h6" in entry["routes"]]
    if not fresh:
        raise RuntimeError("No fresh h2-h6 installation after the second start")
    print("Second start and new routes:", started, fresh[0], flush=True)


def comparison(folder, link, injected, gap):
    history = events(folder)
    down = next(e for e in history if e["event"] == "down"
                and set(e["link"]) == set(link) and e["timestamp"] >= injected)
    repair = next(e for e in history if e["event"] == "repair"
                  and "h1-h5" in e["routes"] and e["timestamp"] >= down["timestamp"])
    for route in repair["routes"].values():
        if any({a, b} == set(link) for a, b in zip(route, route[1:])):
            raise RuntimeError("Replacement still crosses the failed link")
    if gap is None:
        raise RuntimeError("Missing timestamped ping replies around injection")
    with (folder / "comparison.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["pair", "link", "injected", "detected", "confirmed",
                         "controller_ms", "ping_gap_ms"])
        writer.writerow(["h1-h5", "-".join(link), injected, down["timestamp"],
                         repair["timestamp"], (repair["timestamp"]-down["timestamp"])*1000, gap])
