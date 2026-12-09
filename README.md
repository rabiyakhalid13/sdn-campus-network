# SDN Campus Network

A Mininet/Open vSwitch campus-network testbed controlled by a custom Ryu
OpenFlow 1.3 application. The project compares hop-count routing with
load-aware routing and measures recovery from link failures.

## Final submission

[Read the final group report (PDF)](docs/final-group-report.pdf) or [open the editable Word version](docs/final-group-report.docx).

Rabiya Khalid, Muhammad Hassan and Dinnar Haider completed the experiments on an Ubuntu laptop on 9 December 2026. The controller discovers switches and hosts, installs bidirectional IPv4 routes, monitors directional link utilization and recalculates affected routes after a link failure.

| Scenario | Conditions per policy | Completed trials |
| --- | --- | ---: |
| S1 baseline | One 2 Mbps UDP flow | 10 |
| S2 high load | Two staggered 8 Mbps UDP flows | 10 |
| S3 failure during traffic | Disable a1–d1 or d1–c1 at second 10 | 20 |
| S4 TCP after failure | Zero or one link disabled before transfer | 20 |

Each condition has five repeats per routing policy. The 60 trials produced 70 flow summaries and 2,100 one-second samples. Both policies delivered the light flow with zero UDP loss and reached 100% maximum utilization under high load. The load-aware forward path already avoided the selected link in eight of ten S3 trials, which helps explain its shorter ping gaps.

## Results and evidence

- [Per-flow summary](results/raw/summary.csv) and [one-second measurements](results/raw/timeseries.csv). Match each run ID to its directory under results/raw and its CSV under [controller_stats](results/controller_stats). The summary preserves original laptop paths in the controller_stats_file column. For portable lookup use results/controller_stats followed by the run ID and .csv.
- [Grouped means and sample standard deviations](results/raw/mean_std_by_scenario.csv) and [S1 and S2 comparison](results/raw/baseline_load_aware_comparison.csv). The final report breaks S3 and S4 out by failure condition.
- [Five figures](results/reports/figures) show S2 utilization, S3 ping gaps and sender throughput, and S4 delay and receiver throughput.
- [Recorded environment](docs/environment.txt) and [separate recovery demonstration](results/demo). The scored dataset includes the successful trial 16 retry once. The earlier interrupted attempt and the demonstration contribute no observations to the analysis.

To regenerate the tables and figures from the supplied measurements, run the following from the extracted repository root with Python and the analysis dependencies installed.

```bash
MPLBACKEND=Agg python3 experiments/analyze_results.py
```

For a new live experiment batch, use a separate working copy with a fresh results directory. The runner appends to existing summary and timeseries files.

## Project goals

- Build a redundant three-tier topology with 10 switches, 8 hosts, and 17
  inter-switch links.
- Discover switches, links, and host locations through OpenFlow events.
- Compute routes using hop count or a load-aware edge cost based on link
  utilization.
- Install bidirectional forwarding rules and recalculate paths after failures.
- Provide a terminal view of topology, routes, port utilization, and events.
- Run repeatable traffic and failure experiments; report throughput, delay,
  packet loss, maximum utilization, and recovery time.

## Repository layout

```text
.
├── config/                       # Configuration directory
├── docs/                         # Architecture, experiments and member notes
├── src/campus_sdn/
│   ├── controller/               # Ryu app, routing policies, flows and recovery
│   ├── topology/                 # Hassan's Mininet topology and topology config
│   └── monitoring/               # Port statistics and terminal status view
├── experiments/
│   ├── scenarios/                # Scenario definitions
│   ├── run_scenario.py           # Hassan's S1-S4 experiment runner
│   └── analyze_results.py        # CSV aggregation and plots
├── scripts/                      # Setup, validation and batch-run scripts
├── tests/                        # Offline and Mininet integration tests
└── results/
    ├── raw/                      # Per-run measurements (generated)
    └── reports/figures/          # Generated plots
```

## Verify the topology and run offline tests

Run these commands on a compatible Ubuntu system from the repository root:

```bash
bash scripts/setup_ubuntu.sh
python3 scripts/validate_topology.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The offline topology check should report 10 switches, 8 hosts, 17 inter-switch
links, 8 host links and two link-disjoint example paths between `h1` and `h5`.

## Start the network

From the repository root, start the controller with the F8 terminal dashboard:

```bash
PYTHONPATH=src CAMPUS_DASHBOARD=1 ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py
```

Every five seconds the controller prints switch connectivity, link ports and
directional transmit utilization, IPv4 routes, and the ten most recent events.
Forward follows the displayed left-to-right link order. A dash means no current
measurement is available. A sample older than five seconds is marked stale.
Routes become active after the switches acknowledge installation. Omit
`CAMPUS_DASHBOARD=1` for the usual controller logs.

In a second terminal, start Mininet:

```bash
sudo .venv/bin/python src/campus_sdn/topology/mininet_topology.py \
  --controller-ip 127.0.0.1 --controller-port 6653
```

At the Mininet prompt, run `pingall`; the required result is 0% packet loss.

## Run experiments

On the configured Ubuntu host, launch the controller for an individual trial:

```bash
sudo .venv/bin/python experiments/run_scenario.py \
  --scenario S1 --policy hop \
  --controller-command 'ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py'
```

Use `--policy load` for load-aware routing. When the runner starts the
controller, `SDN_POLICY` selects the policy and `SDN_STATS_CSV` selects the
trial's utilization CSV. These take precedence over the standalone controller
settings `CAMPUS_ROUTING_POLICY` and `CAMPUS_UTILIZATION_CSV`.

The batch runner uses the group's narrowed project-plan scope: five S3 trials
per failure type and S4 with zero or one failed link. S1 and S2 default to five
trials per policy. The supplied submission contains all measured repetitions.

```bash
sudo -E env CONTROLLER_CMD='ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py' \
  bash scripts/run_all.sh
python3 experiments/analyze_results.py
```

The analysis script saves tables under `results/raw/` and figures under
`results/reports/figures/`. The S2 maximum-utilization chart requires real port
statistics from Dinnar's module.

## Run the recovery demo and 60 trials on the laptop

The laptop uses separate Python environments for the Ubuntu Mininet bindings
and the Ryu controller. The experiment interpreter is `.venv/bin/python`
with system packages enabled. The controller runs in `.venv/controller`
with Python 3.9.25, Ryu 4.34 and eventlet 0.30.2. The analysis interpreter
uses pandas 2.3.3 and Matplotlib 3.11.2.

Install the system services from an administrator terminal, then launch the
demo and batch from the repository root:

```bash
sudo apt-get update
sudo apt-get install -y mininet openvswitch-switch iperf3
sudo systemctl enable --now openvswitch-switch
sudo bash scripts/run_laptop_experiments.sh
```

The launcher records the host versions and runs an h1-to-h5 recovery demo
under `results/demo/`. It checks the controller log for recovery confirmation
before starting the 60 measured trials. The batch writes its own summary,
interval data and figures under `results/`.

## Development notes

Each member should work on a separate branch and open a pull request for review.
Hassan's branch can be named `hassan-topology`. Do not push directly to `main`
unless the group explicitly agrees. See the member-specific notes in `docs/`.

## Design documents and earlier planning notes

- [System architecture](docs/architecture.md)
- [Experiment plan](docs/experiments.md)
- [Hassan integration contract](docs/HASSAN_INTEGRATION.md)
- [Hassan report contribution](docs/hassan_report_section.md)
- [Hassan task checklist](docs/hassan_task_checklist.md)
