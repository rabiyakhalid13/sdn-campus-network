# Experiment and results plan

## Scenario registry

Define the proposal's four scenarios (`S1`–`S4`) as data under
`experiments/scenarios/`, rather than branching on scenario names throughout
the runner. Each definition should specify topology, routing policy, traffic
workload, failure injection (if applicable), run duration, warm-up, and
repetition count. Keep the final S1–S4 parameters aligned with the proposal
and record any deviations in the report.

Compare the hop-count baseline and load-aware policy under the applicable
scenarios. For failure scenarios, record the injected link and the time from
failure detection to restored end-to-end connectivity.

## Measurements

Record at least:

- Throughput (bit/s)
- End-to-end delay (ms)
- Packet loss (packets and percentage)
- Maximum observed link utilization (percentage)
- Recovery time (ms), for failure runs

Use the same traffic duration, warm-up, topology, and offered load when
comparing policies. Repeat each case and report both the per-run observations
and summary statistics; do not discard failed runs without recording them.

## Output layout

```text
results/
├── raw/
│   └── <scenario>/<policy>/<run-id>.csv
└── reports/
    ├── summary.csv
    └── figures/
```

Each raw record should include run metadata (`scenario`, `policy`, `run_id`,
`timestamp`, `seed`, topology/configuration identifiers) alongside measured
values. Use a consistent unit suffix in column names, for example
`throughput_bps`, `delay_ms`, `loss_pct`, `max_utilization_pct`, and
`recovery_ms`. Preserve raw measurements so summary tables and figures can be
regenerated with pandas and matplotlib.

## Planned workflow

The eventual experiment runner should:

1. Load a scenario and controller configuration.
2. Start the topology and controller, then verify host connectivity.
3. Run the traffic workload and capture measurements.
4. Inject and timestamp failures when specified by the scenario.
5. Save metadata and measurements to a unique raw CSV, including unsuccessful
   runs and error details.
6. Stop the topology cleanly; analyze raw files separately to produce
   summaries and plots.

Execution commands are intentionally omitted until the runner and setup
scripts are implemented.
