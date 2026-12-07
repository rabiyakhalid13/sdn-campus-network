#!/usr/bin/env python3
"""Create result tables and graphs from real experiment CSV files.

Run after experiments:
    python3 experiments/analyze_results.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "results" / "raw"
GRAPH_DIR = ROOT / "results" / "reports" / "figures"


def save_group_summary(data, columns, output_name):
    available = [column for column in columns if column in data.columns]
    if not available:
        return
    grouped = data.groupby(["scenario", "policy", "flow"], dropna=False)[available].agg(["mean", "std"])
    grouped.to_csv(RAW_DIR / output_name)


def make_s2_utilization_chart(data):
    s2 = data[data["scenario"] == "S2"].drop_duplicates(subset=["run_id"])
    if s2.empty or s2["max_link_utilization_pct"].notna().sum() == 0:
        print("S2 utilization chart skipped: controller utilization CSV data is not available yet.")
        return
    grouped = s2.groupby("policy")["max_link_utilization_pct"].agg(["mean", "std"])
    ax = grouped["mean"].plot(kind="bar", yerr=grouped["std"], capsize=4)
    ax.set_title("S2: Maximum link utilization")
    ax.set_xlabel("Routing policy")
    ax.set_ylabel("Maximum link utilization (%)")
    ax.set_ylim(bottom=0)
    plt.tight_layout()
    plt.savefig(GRAPH_DIR / "s2_max_link_utilization.png", dpi=160)
    plt.close()


def make_s3_throughput_chart(timeseries):
    s3 = timeseries[timeseries["scenario"] == "S3"].copy()
    if s3.empty:
        print("S3 throughput chart skipped: no S3 interval data found.")
        return
    s3["second"] = pd.to_numeric(s3["second"], errors="coerce")
    s3["throughput_mbps"] = pd.to_numeric(s3["throughput_mbps"], errors="coerce")
    grouped = s3.groupby(["policy", "second"])["throughput_mbps"].mean().reset_index()
    fig, ax = plt.subplots()
    for policy in sorted(grouped["policy"].dropna().unique()):
        piece = grouped[grouped["policy"] == policy]
        ax.plot(piece["second"], piece["throughput_mbps"], marker="o", label=policy)
    ax.axvline(10, linestyle="--", label="Link failure at 10 s")
    ax.set_title("S3: Throughput during link failure")
    ax.set_xlabel("Seconds from traffic start")
    ax.set_ylabel("Throughput (Mbps)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPH_DIR / "s3_throughput_during_failure.png", dpi=160)
    plt.close(fig)


def make_s3_recovery_chart(data):
    s3 = data[data["scenario"] == "S3"].drop_duplicates(subset=["run_id"])
    s3 = s3.dropna(subset=["recovery_time_ms"])
    if s3.empty:
        print("S3 recovery chart skipped: no measurable ping recovery gaps found.")
        return
    grouped = s3.groupby(["failure_link_type", "policy"])["recovery_time_ms"].agg(["mean", "std"])
    ax = grouped["mean"].unstack().plot(kind="bar", yerr=grouped["std"].unstack(), capsize=4)
    ax.set_title("S3: Ping-gap recovery time")
    ax.set_xlabel("Failed link type")
    ax.set_ylabel("Recovery gap (ms)")
    ax.legend(title="Policy")
    plt.tight_layout()
    plt.savefig(GRAPH_DIR / "s3_recovery_time.png", dpi=160)
    plt.close()


def make_s4_charts(data):
    s4 = data[data["scenario"] == "S4"].copy()
    if s4.empty:
        print("S4 charts skipped: no S4 results found.")
        return
    s4 = s4.drop_duplicates(subset=["run_id"])
    for metric, title, ylabel, filename in (
        ("mean_rtt_ms", "S4: Delay versus failed links", "Mean ping RTT (ms)", "s4_delay_vs_failures.png"),
        ("throughput_mbps", "S4: Throughput versus failed links", "Throughput (Mbps)", "s4_throughput_vs_failures.png"),
    ):
        s4[metric] = pd.to_numeric(s4[metric], errors="coerce")
        plot_data = s4.dropna(subset=[metric])
        if plot_data.empty:
            print("{} skipped: no valid {} data.".format(title, metric))
            continue
        grouped = plot_data.groupby(["policy", "failed_links"])[metric].mean().reset_index()
        fig, ax = plt.subplots()
        for policy in sorted(grouped["policy"].dropna().unique()):
            piece = grouped[grouped["policy"] == policy]
            ax.plot(piece["failed_links"], piece[metric], marker="o", label=policy)
        ax.set_title(title)
        ax.set_xlabel("Number of failed links")
        ax.set_ylabel(ylabel)
        ax.set_xticks([0, 1])
        ax.legend()
        fig.tight_layout()
        fig.savefig(GRAPH_DIR / filename, dpi=160)
        plt.close(fig)


def main():
    summary_path = RAW_DIR / "summary.csv"
    timeseries_path = RAW_DIR / "timeseries.csv"
    if not summary_path.exists():
        raise SystemExit("No results found. Run experiments first: {}".format(summary_path))

    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(summary_path)
    for column in ("throughput_mbps", "packet_loss_pct", "mean_rtt_ms",
                   "recovery_time_ms", "failed_links", "max_link_utilization_pct"):
        if column in data.columns:
            data[column] = pd.to_numeric(data[column], errors="coerce")

    save_group_summary(
        data,
        ["throughput_mbps", "packet_loss_pct", "mean_rtt_ms", "max_link_utilization_pct"],
        "mean_std_by_scenario.csv",
    )
    comparison = data[data["scenario"].isin(["S1", "S2"])].copy()
    comparison = comparison.groupby(["scenario", "policy", "flow"], dropna=False)[
        ["throughput_mbps", "packet_loss_pct", "mean_rtt_ms"]
    ].agg(["mean", "std"])
    comparison.to_csv(RAW_DIR / "baseline_load_aware_comparison.csv")

    if timeseries_path.exists():
        timeseries = pd.read_csv(timeseries_path)
        make_s3_throughput_chart(timeseries)
    else:
        print("No timeseries.csv file found; interval charts will be skipped.")

    make_s2_utilization_chart(data)
    make_s3_recovery_chart(data)
    make_s4_charts(data)

    print("\nAnalysis complete.")
    print("Tables: {}".format(RAW_DIR))
    print("Graphs: {}".format(GRAPH_DIR))
    print("Charts requiring controller utilization are produced only after real stats are supplied.")


if __name__ == "__main__":
    main()
