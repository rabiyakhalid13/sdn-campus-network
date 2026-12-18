#!/usr/bin/env python3
"""Print controller barrier time and ping gap side by side for ONE new S3 run.

Missing or unaffected recovery remains blank; it is never converted to zero.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

# Support execution as a script and import from the offline tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments.run_scenario import parse_ping


def comparison_rows(run_dir):
    run_dir = Path(run_dir)
    injection = json.loads((run_dir / "failure_injection.json").read_text())
    start = injection["request_start_epoch"]
    end = injection["request_return_epoch"]
    ping = parse_ping(run_dir / "ping_h1_h5.txt", start)
    events = []
    for line in (run_dir / "controller.log").read_text(errors="replace").splitlines():
        if "RECOVERY_EVENT " not in line:
            continue
        try:
            item = json.loads(line.split("RECOVERY_EVENT ", 1)[1])
        except ValueError:
            continue
        # A run can contain more than one event; keep only this injection window
        # and the following second for notification scheduling. No historical
        # unstructured timestamps are inferred.
        if start <= item["detected_epoch"] <= end + 1.0:
            events.append(item)
    completions = [x for x in events if x["event"] != "detected"]
    if not completions:
        completions = [{"event": "no_completed_controller_record"}]
    for item in completions:
        yield {
            "recovery_id": item.get("recovery_id", ""),
            "status": item["event"],
            "pair": " / ".join(item.get("pair", [])),
            "controller_detection_to_barrier_ms": (
                item["elapsed_ms"] if item["event"] == "confirmed" else ""),
            "ping_reply_gap_ms": ping.get("recovery_time_ms"),
            "injection_request_ms": (end - start) * 1000.0,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path, help="results/.../raw/<run_id>")
    args = parser.parse_args()
    try:
        rows = list(comparison_rows(args.run_dir))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, "Cannot compare this run: %s\nNeeds a fresh S3 run with timing metadata.\n" % error)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
