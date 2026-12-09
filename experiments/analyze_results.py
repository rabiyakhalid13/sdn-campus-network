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


def make_s3_throughput_chart(timeseries, summary):
    s3 = timeseries[timeseries["scenario"] == "S3"].copy()
    if s3.empty:
        print("S3 throughput chart skipped: no S3 interval data found.")
        return
    # iperf interval end timestamps vary slightly across runs. Align by the
    # interval number within each flow before averaging the five replicates.
    s3 = s3.sort_values(["run_id", "flow", "second"])
    s3["interval"] = s3.groupby(["run_id", "flow"]).cumcount() + 1
    kinds = summary[["run_id", "failure_link_type"]].drop_duplicates()
    s3 = s3.merge(kinds, on="run_id", validate="many_to_one")
    grouped = s3.groupby(["failure_link_type", "policy", "interval"])["throughput_mbps"].mean()
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True, constrained_layout=True)
    for ax, kind in zip(axes, ("access-distribution", "distribution-core")):
        for policy in ("hop", "load"):
            if (kind, policy) in grouped.index.droplevel("interval"):
                series = grouped.loc[(kind, policy)]
                ax.plot(series.index, series.values, label=policy)
        ax.axvline(10, color="0.4", linestyle="--", label="Link disabled")
        ax.set_title(kind.replace("-", " to ").capitalize())
        ax.set_xlabel("Seconds from traffic start")
        ax.set_ylim(bottom=0)
        ax.legend()
    axes[0].set_ylabel("Sender throughput (Mbps)")
    fig.suptitle("S3 · Mean UDP sending rate across the link failure")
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
    ax.set_title("S3 · Ping gap across the link failure")
    ax.tick_params(axis="x", labelrotation=0)
    ax.set_xlabel("Failed link type")
    ax.set_ylabel("Ping reply gap (ms)")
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
        make_s3_throughput_chart(timeseries, data)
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
