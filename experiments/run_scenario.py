#!/usr/bin/env python3
"""Run one of the approved SDN campus network scenarios in Mininet.

Examples (run from the repository root, inside the shared Ubuntu VM):
  sudo .venv/bin/python experiments/run_scenario.py --scenario S1 --policy hop
  sudo .venv/bin/python experiments/run_scenario.py --scenario S3 --policy load --failure-link a1-d1
  sudo .venv/bin/python experiments/run_scenario.py --scenario S1 --policy hop \
      --controller-command 'ryu-manager path/to/controller_app.py'

The controller command is optional. When supplied, this script starts it and sets
SDN_POLICY, SDN_RUN_ID and SDN_STATS_CSV in its environment.
"""

import argparse
import csv
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from campus_sdn.topology.config import SWITCH_LINKS


SUMMARY_FIELDS = [
    "run_id", "scenario", "policy", "trial", "flow", "source", "destination",
    "transport", "offered_rate_mbps", "throughput_mbps", "packet_loss_pct",
    "mean_rtt_ms", "recovery_time_ms", "failed_links", "failure_link",
    "failure_link_type", "max_link_utilization_pct", "controller_stats_file",
]
TIMESERIES_FIELDS = [
    "run_id", "scenario", "policy", "trial", "flow", "second",
    "throughput_mbps", "packet_loss_pct",
]


def append_csv(path, fieldnames, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        if needs_header:
            writer.writeheader()
        for row in rows:
            writer.writerow(row)


def run_id_for(scenario, policy, trial):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return "{}_{}_r{:02d}_{}".format(scenario, policy, trial, stamp)


def stop_process(process, wait_seconds=4):
    if process is None:
        return
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=wait_seconds)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=wait_seconds)


def stop_controller(process, wait_seconds=5):
    """Stop the controller process group so child processes are not left behind."""
    if process is None or process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=wait_seconds)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=wait_seconds)


def parse_iperf(path):
    """Return final throughput/loss and one-second throughput samples from iperf3 JSON."""
    result = {"throughput_mbps": None, "packet_loss_pct": None, "intervals": []}
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return result

    end_data = data.get("end", {})
    final = None
    for key in ("sum_received", "sum", "sum_sent"):
        value = end_data.get(key)
        if isinstance(value, dict) and value.get("bits_per_second") is not None:
            final = value
            break
    if final is not None:
        result["throughput_mbps"] = float(final["bits_per_second"]) / 1000000.0
        loss = final.get("lost_percent")
        if loss is not None:
            result["packet_loss_pct"] = float(loss)

    for index, interval in enumerate(data.get("intervals", []), start=1):
        sample = interval.get("sum")
        if not isinstance(sample, dict):
            streams = interval.get("streams", [])
            sample = streams[0] if streams else {}
        bits = sample.get("bits_per_second")
        if bits is None:
            continue
        result["intervals"].append({
            "second": sample.get("end", index),
            "throughput_mbps": float(bits) / 1000000.0,
            "packet_loss_pct": sample.get("lost_percent"),
        })
    return result


def parse_ping(path, failure_epoch=None):
    """Read timestamped Linux ping output and calculate RTT/recovery measurements."""
    values = []
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        content = ""

    pattern = re.compile(r"\[(\d+(?:\.\d+)?)\].*?time[=<]([\d.]+)\s*ms")
    for match in pattern.finditer(content):
        values.append((float(match.group(1)), float(match.group(2))))

    rtts = [item[1] for item in values]
    mean_rtt = sum(rtts) / len(rtts) if rtts else None
    loss_match = re.search(r"([\d.]+)%\s+packet loss", content)
    loss_pct = float(loss_match.group(1)) if loss_match else None
    max_gap_ms = None
    recovery_ms = None

    if len(values) > 1:
        gaps = [values[i][0] - values[i - 1][0] for i in range(1, len(values))]
        max_gap_ms = max(gaps) * 1000.0

    if failure_epoch is not None:
        before = [stamp for stamp, _rtt in values if stamp < failure_epoch]
        after = [stamp for stamp, _rtt in values if stamp >= failure_epoch]
        if before and after:
            recovery_ms = (min(after) - max(before)) * 1000.0

    return {
        "mean_rtt_ms": mean_rtt,
        "packet_loss_pct": loss_pct,
        "recovery_time_ms": recovery_ms,
        "max_ping_gap_ms": max_gap_ms,
        "reply_count": len(values),
    }


def read_max_utilization(stats_path, *traffic_files):
    """Peak across link directions while all measured transfers overlap."""
    if not stats_path.exists():
        return None
    starts = []
    ends = []
    for path in traffic_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("error"):
            raise ValueError(data["error"])
        stamp = data["start"]["timestamp"]
        if "timemillisecs" in stamp:
            start = stamp["timemillisecs"] / 1000
        else:
            start = stamp["timesecs"]
        totals = data["end"]
        receiver = totals.get("sum_received") or totals["sum"]
        starts.append(start)
        ends.append(start + receiver["seconds"])

    window_start = max(starts)
    window_end = min(ends)
    with stats_path.open(newline="", encoding="utf-8") as stream:
        values = [float(row["utilization"]) * 100 for row in csv.DictReader(stream)
                  if window_start <= float(row["timestamp"]) <= window_end]
    if not values:
        raise ValueError("No controller samples during measured traffic")
    return max(values)


def write_failure_metadata(run_dir, failure_link, failure_epoch, request_started):
    """Keep PR11's short metadata and the detailed timing-comparison format."""
    returned_epoch = time.time()
    duration_ms = (time.monotonic() - request_started) * 1000.0
    (run_dir / "failure_injection.json").write_text(json.dumps({
        "link": list(failure_link),
        "request_start_epoch": failure_epoch,
        "request_return_epoch": returned_epoch,
        "request_duration_ms": duration_ms,
        "ping_gap_boundary": "request_start_epoch",
        "note": "The actual link transition occurs within this request interval."
    }, indent=2) + "\n", encoding="utf-8")
    (run_dir / "injection.json").write_text(json.dumps({
        "epoch": failure_epoch, "link": list(failure_link)
    }, indent=2) + "\n", encoding="utf-8")


def start_iperf_server(host, port):
    return host.popen(
        ["iperf3", "-s", "-p", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def start_iperf_client(source, destination, port, duration, output_path,
                        udp_rate=None):
    command = [
        "iperf3", "-c", destination.IP(), "-p", str(port),
        "-t", str(duration), "-i", "1", "-J",
    ]
    if udp_rate:
        command.extend(["-u", "-b", udp_rate])
    output_handle = output_path.open("w", encoding="utf-8")
    process = source.popen(command, stdout=output_handle, stderr=subprocess.STDOUT)
    return process, output_handle


def start_ping(source, destination, interval, duration, output_path):
    output_handle = output_path.open("w", encoding="utf-8")
    process = source.popen(
        ["ping", "-D", "-i", str(interval), "-w", str(duration + 5), destination.IP()],
        stdout=output_handle,
        stderr=subprocess.STDOUT,
    )
    return process, output_handle


def wait_for_client(process, output_handle, timeout):
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_process(process)
    output_handle.flush()
    output_handle.close()


def link_type_for(link):
    for a, b, _bw, _delay, kind in SWITCH_LINKS:
        if {a, b} == set(link):
            return kind
    raise ValueError("{}-{} is not an inter-switch link in this topology".format(*link))


def apply_link_failure(network, link):
    link_type_for(link)  # Validate before changing the running topology.
    network.configLinkStatus(link[0], link[1], "down")
    print("Link disabled: {} <-> {}".format(link[0], link[1]))


def build_summary(run_id, scenario, policy, trial, flow, source, destination,
                  transport, offered_rate, iperf_data, ping_data=None,
                  failure_link=None, failed_links=0, max_utilization=None,
                  stats_path=None):
    return {
        "run_id": run_id,
        "scenario": scenario,
        "policy": policy,
        "trial": trial,
        "flow": flow,
        "source": source,
        "destination": destination,
        "transport": transport,
        "offered_rate_mbps": offered_rate,
        "throughput_mbps": iperf_data.get("throughput_mbps"),
        "packet_loss_pct": (
            iperf_data.get("packet_loss_pct")
            if iperf_data.get("packet_loss_pct") is not None
            else (ping_data or {}).get("packet_loss_pct")
        ),
        "mean_rtt_ms": (ping_data or {}).get("mean_rtt_ms"),
        "recovery_time_ms": (ping_data or {}).get("recovery_time_ms"),
        "failed_links": failed_links,
        "failure_link": "-".join(failure_link) if failure_link else "",
        "failure_link_type": link_type_for(failure_link) if failure_link else "",
        "max_link_utilization_pct": max_utilization,
        "controller_stats_file": str(stats_path) if stats_path else "",
    }


def add_timeseries_rows(run_id, scenario, policy, trial, flow, iperf_data):
    rows = []
    for item in iperf_data.get("intervals", []):
        rows.append({
            "run_id": run_id,
            "scenario": scenario,
            "policy": policy,
            "trial": trial,
            "flow": flow,
            "second": item.get("second"),
            "throughput_mbps": item.get("throughput_mbps"),
            "packet_loss_pct": item.get("packet_loss_pct"),
        })
    return rows


def run_scenario(args):
    if os.geteuid() != 0:
        raise SystemExit("Mininet requires root privileges. Run this command with sudo.")

    run_id = run_id_for(args.scenario, args.policy, args.trial)
    results_dir = args.results_dir.resolve()
    raw_dir = results_dir / "raw"
    run_dir = raw_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    stats_path = results_dir / "controller_stats" / (run_id + ".csv")
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    controller_log_path = run_dir / "controller.log"
    controller_process = None
    controller_log_handle = None
    network = None
    summary_rows = []
    timeseries_rows = []
    failure_link = None
    failed_links = 0
    failure_epoch = None

    environment = os.environ.copy()
    environment["SDN_POLICY"] = args.policy
    environment["SDN_RUN_ID"] = run_id
    environment["SDN_STATS_CSV"] = str(stats_path)
    environment["SDN_RESULTS_DIR"] = str(run_dir)

    try:
        # Import Mininet only when a live experiment is actually requested.
        from campus_sdn.topology.mininet_topology import create_network

        if args.controller_command:
            controller_log_handle = controller_log_path.open("w", encoding="utf-8")
            controller_command = shlex.split(args.controller_command)
            if not controller_command:
                raise ValueError("--controller-command cannot be empty")
            python_path = environment.get("PYTHONPATH")
            environment["PYTHONPATH"] = str(SRC)
            if python_path:
                environment["PYTHONPATH"] += os.pathsep + python_path
            controller_process = subprocess.Popen(
                controller_command,
                cwd=str(ROOT),
                env=environment,
                stdout=controller_log_handle,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            time.sleep(args.controller_startup_wait)
            if controller_process.poll() is not None:
                raise RuntimeError(
                    "The controller command exited early. Check {}".format(controller_log_path)
                )
        else:
            print("NOTE: no controller command supplied; the controller must already be running.")
            print("The --policy label will be recorded, but this script cannot change an external controller's policy.")

        network = create_network(args.controller_ip, args.controller_port)
        time.sleep(2)
        if hasattr(network, "waitConnected"):
            try:
                network.waitConnected(timeout=8)
            except TypeError:
                network.waitConnected(8)

        print("\nPre-flight check: pingall")
        network.pingAll()
        preflight_loss = network.pingAll()
        if preflight_loss is not None and float(preflight_loss) > 0.0:
            raise RuntimeError(
                "Pre-flight pingall still has packet loss ({}%). Fix controller/topology before measuring.".format(
                    preflight_loss
                )
            )

        hosts = {name: network.get(name) for name in ["h1", "h2", "h5", "h6"]}

        if args.scenario == "S1":
            server = start_iperf_server(hosts["h5"], 5201)
            time.sleep(0.5)
            ping_path = run_dir / "ping_h1_h5.txt"
            ping_process, ping_file = start_ping(
                hosts["h1"], hosts["h5"], 0.1, args.duration, ping_path
            )
            client_path = run_dir / "iperf_h1_h5.json"
            client, client_file = start_iperf_client(
                hosts["h1"], hosts["h5"], 5201, args.duration, client_path, "2M"
            )
            wait_for_client(client, client_file, args.duration + 20)
            stop_process(ping_process)
            ping_file.flush()
            ping_file.close()
            stop_process(server)
            iperf_data = parse_iperf(client_path)
            ping_data = parse_ping(ping_path)
            summary_rows.append(build_summary(
                run_id, "S1", args.policy, args.trial, "udp_h1_h5",
                "h1", "h5", "UDP", 2, iperf_data, ping_data,
                max_utilization=read_max_utilization(stats_path, client_path), stats_path=stats_path,
            ))
            timeseries_rows += add_timeseries_rows(
                run_id, "S1", args.policy, args.trial, "udp_h1_h5", iperf_data
            )

        elif args.scenario == "S2":
            server_one = start_iperf_server(hosts["h5"], 5201)
            server_two = start_iperf_server(hosts["h6"], 5202)
            time.sleep(0.5)
            path_one = run_dir / "iperf_h1_h5.json"
            path_two = run_dir / "iperf_h2_h6.json"
            client_one, file_one = start_iperf_client(
                hosts["h1"], hosts["h5"], 5201, args.duration, path_one, "8M"
            )
            time.sleep(5)
            client_two, file_two = start_iperf_client(
                hosts["h2"], hosts["h6"], 5202, args.duration, path_two, "8M"
            )
            wait_for_client(client_one, file_one, args.duration + 20)
            wait_for_client(client_two, file_two, args.duration + 20)
            stop_process(server_one)
            stop_process(server_two)
            peak = read_max_utilization(stats_path, path_one, path_two)
            for flow_name, source, destination, path in (
                ("udp_h1_h5", "h1", "h5", path_one),
                ("udp_h2_h6", "h2", "h6", path_two),
            ):
                data = parse_iperf(path)
                summary_rows.append(build_summary(
                    run_id, "S2", args.policy, args.trial, flow_name,
                    source, destination, "UDP", 8, data,
                    max_utilization=peak, stats_path=stats_path,
                ))
                timeseries_rows += add_timeseries_rows(
                    run_id, "S2", args.policy, args.trial, flow_name, data
                )

        elif args.scenario == "S3":
            failure_link = tuple(args.failure_link.split("-"))
            if len(failure_link) != 2:
                raise ValueError("--failure-link must look like a1-d1 or d1-c1")
            failure_kind = link_type_for(failure_link)
            if failure_kind not in ("access-distribution", "distribution-core"):
                raise ValueError("S3 failure must be access-distribution or distribution-core")
            server = start_iperf_server(hosts["h5"], 5201)
            time.sleep(0.5)
            ping_path = run_dir / "ping_h1_h5.txt"
            ping_process, ping_file = start_ping(
                hosts["h1"], hosts["h5"], 0.01, args.duration, ping_path
            )
            client_path = run_dir / "iperf_h1_h5.json"
            client, client_file = start_iperf_client(
                hosts["h1"], hosts["h5"], 5201, args.duration, client_path, "5M"
            )
            start_time = time.monotonic()
            time.sleep(max(0.0, args.failure_at - (time.monotonic() - start_time)))
            failure_epoch = time.time()
            request_started = time.monotonic()
            apply_link_failure(network, failure_link)
            write_failure_metadata(run_dir, failure_link, failure_epoch, request_started)
            failed_links = 1
            wait_for_client(client, client_file, args.duration + 20)
            stop_process(ping_process)
            ping_file.flush()
            ping_file.close()
            stop_process(server)
            iperf_data = parse_iperf(client_path)
            ping_data = parse_ping(ping_path, failure_epoch)
            summary_rows.append(build_summary(
                run_id, "S3", args.policy, args.trial, "udp_h1_h5",
                "h1", "h5", "UDP", 5, iperf_data, ping_data,
                failure_link=failure_link, failed_links=1,
                max_utilization=read_max_utilization(stats_path, client_path), stats_path=stats_path,
            ))
            timeseries_rows += add_timeseries_rows(
                run_id, "S3", args.policy, args.trial, "udp_h1_h5", iperf_data
            )
            (run_dir / "ping_measurements.txt").write_text(
                "Recovery time is the interval between the last successful ping before "
                "the failure and the first successful ping after it.\n"
                "Measured recovery gap (ms): {}\n".format(ping_data.get("recovery_time_ms")),
                encoding="utf-8",
            )

        elif args.scenario == "S4":
            if args.failed_links == 1:
                failure_link = tuple(args.failure_link.split("-"))
                if len(failure_link) != 2:
                    raise ValueError("--failure-link must look like a1-d1 or d1-c1")
                apply_link_failure(network, failure_link)
                failed_links = 1
                print("Connectivity check after failure: pingall")
                network.pingAll()
                post_failure_loss = network.pingAll()
                if post_failure_loss is not None and float(post_failure_loss) > 0.0:
                    raise RuntimeError("The selected S4 link failure disconnected the network.")

            server = start_iperf_server(hosts["h5"], 5201)
            time.sleep(0.5)
            ping_path = run_dir / "ping_h1_h5.txt"
            ping_process, ping_file = start_ping(
                hosts["h1"], hosts["h5"], 0.1, args.duration, ping_path
            )
            client_path = run_dir / "iperf_h1_h5.json"
            client, client_file = start_iperf_client(
                hosts["h1"], hosts["h5"], 5201, args.duration, client_path
            )
            wait_for_client(client, client_file, args.duration + 20)
            stop_process(ping_process)
            ping_file.flush()
            ping_file.close()
            stop_process(server)
            iperf_data = parse_iperf(client_path)
            ping_data = parse_ping(ping_path)
            summary_rows.append(build_summary(
                run_id, "S4", args.policy, args.trial, "tcp_h1_h5",
                "h1", "h5", "TCP", "TCP default", iperf_data, ping_data,
                failure_link=failure_link, failed_links=failed_links,
                max_utilization=read_max_utilization(stats_path, client_path), stats_path=stats_path,
            ))
            timeseries_rows += add_timeseries_rows(
                run_id, "S4", args.policy, args.trial, "tcp_h1_h5", iperf_data
            )

        append_csv(raw_dir / "summary.csv", SUMMARY_FIELDS, summary_rows)
        append_csv(raw_dir / "timeseries.csv", TIMESERIES_FIELDS, timeseries_rows)
        print("\nSaved run: {}".format(run_id))
        print("Summary CSV: {}".format(raw_dir / "summary.csv"))
        print("Raw logs: {}".format(run_dir))
        print("Controller stats expected at: {}".format(stats_path))

    finally:
        if network is not None:
            network.stop()
        stop_controller(controller_process)
        if controller_log_handle is not None:
            controller_log_handle.flush()
            controller_log_handle.close()


def main():
    parser = argparse.ArgumentParser(description="Run one SDN campus network experiment.")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results",
                        help="Output folder for this run, including raw logs and controller statistics.")
    parser.add_argument("--scenario", required=True, choices=["S1", "S2", "S3", "S4"])
    parser.add_argument("--policy", required=True, choices=["hop", "load"])
    parser.add_argument("--trial", type=int, default=1)
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--controller-ip", default="127.0.0.1")
    parser.add_argument("--controller-port", type=int, default=6653)
    parser.add_argument("--controller-command", default="",
                        help="Optional shell command used to start the group controller.")
    parser.add_argument("--controller-startup-wait", type=float, default=3.0)
    parser.add_argument("--failure-at", type=float, default=10.0,
                        help="S3 link failure time in seconds from traffic start.")
    parser.add_argument("--failure-link", default="a1-d1",
                        help="Inter-switch link to fail, e.g. a1-d1 or d1-c1.")
    parser.add_argument("--failed-links", type=int, choices=[0, 1], default=0,
                        help="S4 only: project-plan scope is zero or one failed link.")
    args = parser.parse_args()

    if args.duration < 15:
        parser.error("--duration should be at least 15 seconds for the required scenarios")
    if args.scenario == "S3" and args.failure_at >= args.duration:
        parser.error("For S3, --failure-at must be smaller than --duration")
    if args.scenario == "S4" and args.failed_links == 0:
        args.failure_link = ""
    if args.scenario == "S3" and args.failure_link == "a1-d1":
        print("S3 access-to-distribution trial selected. Confirm this link is on the active path.")
    if args.scenario == "S3" and args.failure_link == "d1-c1":
        print("S3 distribution-to-core trial selected. Confirm this link is on the active path.")

    if args.scenario == "S3" and not args.failure_link:
        args.failure_link = "a1-d1"
    if args.scenario == "S4" and args.failed_links == 1 and not args.failure_link:
        args.failure_link = "a1-d1"

    run_scenario(args)


if __name__ == "__main__":
    main()
