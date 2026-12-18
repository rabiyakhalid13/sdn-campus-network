# SDN Campus Network

A Mininet/Open vSwitch campus-network testbed controlled by a custom Ryu
OpenFlow 1.3 application. The project compares hop-count routing with
load-aware routing and measures recovery from link failures.

## Final submission

[Read the final group report (PDF)](docs/final-group-report.pdf) or [open the editable Word version](docs/final-group-report.docx).

The group recorded experiments on an Ubuntu laptop on 9 December 2026. The controller discovers switches and hosts, installs bidirectional IPv4 routes, monitors directional link utilization and recalculates affected routes after a link failure.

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
├── docs/                         # Architecture, experiments and final report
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

## Submission package and reproducibility

- [Final submission checklist and remaining live checks](docs/SUBMISSION_CHECKLIST.md)
- [Isolated setup and short live demo](docs/SETUP_AND_DEMO.md)
- [Presentation](docs/final-presentation.pptx)
- [External tools and references](docs/REFERENCES.md)

The historical 60-trial dataset is preserved unchanged. New timing instrumentation
and a two-second dashboard are submission-review fixes, not evidence that the
historical batch used them. Fresh recovery timestamps require a new live run.

## Verify the topology and run offline tests

Run these commands on a compatible Ubuntu system from the repository root:

```bash
# No installation is needed for the dependency-free tests.
python3 scripts/validate_topology.py
python3 scripts/run_tests.py
# In a compatible controller environment, require all Ryu-dependent tests:
# .venv-controller/bin/python scripts/run_tests.py --require-ryu
```

The offline topology check should report 10 switches, 8 hosts, 17 inter-switch
links, 8 host links and two link-disjoint example paths between `h1` and `h5`.

## Start the network

The commands below assume an already configured, dedicated laptop environment.
For isolated installation and the port-6655 VM demo, follow
[SETUP_AND_DEMO.md](docs/SETUP_AND_DEMO.md). Do not run system setup scripts over
a working VM without reviewing their package/service changes.


From the repository root, start the controller with the F8 terminal dashboard:

```bash
PYTHONPATH=src CAMPUS_DASHBOARD=1 ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py
```

Every two seconds the controller prints switch connectivity, link ports and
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
`results/reports/figures/`. The runner measures the highest directional utilization during the
iperf3 transfer, using its start timestamp and receiver duration. For S2 it
counts only samples within the overlap of both transfers. S3 records the link
and failure-command start in each new run's `injection.json`. The detailed
`failure_injection.json` request bracket is also retained for the recovery
comparison tool. These are future-run changes; historical measurements stay unchanged.

## Run the recovery demo and 60 trials on the laptop

The recorded experiment laptop used separate Python environments for the Ubuntu Mininet bindings
and the Ryu controller. The experiment interpreter is `.venv/bin/python`
with system packages enabled. The controller runs in `.venv/controller`
with Python 3.9.25, Ryu 4.34 and eventlet 0.30.2. The analysis interpreter
uses pandas 2.3.3 and Matplotlib 3.11.2.

For a new batch, use a separate checkout with empty result directories.
The recorded laptop used system Python 3.14.4 and a separate Python 3.9.25
installation for the controller. With both interpreters available, prepare
the two environments from the repository root. These setup commands use
the recorded versions. A fresh laptop installation remains untested.

```bash
sudo apt-get update
sudo apt-get install -y mininet openvswitch-switch iperf3 python3-venv python3-dev build-essential
sudo systemctl enable --now openvswitch-switch
/usr/bin/python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install pandas==2.3.3 matplotlib==3.11.2
python3.9 -m venv .venv/controller
.venv/controller/bin/python -m pip install pip==24.0 setuptools==58.0.4 wheel==0.43.0
.venv/controller/bin/python -m pip install --no-build-isolation -r requirements-controller-py39.txt
.venv/controller/bin/ryu-manager --version
sudo bash scripts/run_laptop_experiments.sh
```

The launcher records the host versions and runs an h1-to-h5 recovery demo
under `results/demo/`. It checks the controller log for recovery confirmation
before starting the 60 measured trials. The batch writes its own summary,
interval data and figures under `results/`.

## Design documents

- [System architecture](docs/architecture.md)
- [Experiment plan](docs/experiments.md)

## Rabiya's verified Ubuntu VM setup

This is an existing tested VM setup, separate from the experiment laptop
described above. These are run instructions, not a clean-install recipe.

- Ubuntu 20.04, Python 3.8.10
- Ryu 4.34 at ~/.local/bin/ryu-manager
- Mininet 2.3.0 in .venv-mininet
- Repository: ~/sdn-campus-network
- Controller port: 6655

### Terminal 1: controller

```bash
cd ~/sdn-campus-network
RUN_DIR=$(mktemp -d /tmp/campus-vm-XXXXXX)

env -u SDN_POLICY -u SDN_STATS_CSV \
  PYTHONPATH="$PWD/src" \
  CAMPUS_ROUTING_POLICY=hop_count \
  CAMPUS_DASHBOARD=1 \
  CAMPUS_UTILIZATION_CSV="$RUN_DIR/utilization.csv" \
  "$HOME/.local/bin/ryu-manager" \
  --observe-links --ofp-tcp-listen-port 6655 \
  campus_sdn.controller.ryu_controller 2>&1 | tee "$RUN_DIR/controller.txt"
```

### Terminal 2: topology

```bash
cd ~/sdn-campus-network
sudo .venv-mininet/bin/python src/campus_sdn/topology/mininet_topology.py \
  --controller-ip 127.0.0.1 --controller-port 6655
```

Wait for the controller's `Initial topology ready: 10 switches, 17 links`
message before testing traffic. Run `pingall` at the Mininet prompt.

To stop: enter `exit` in Mininet, wait for cleanup, then press Ctrl+C
in the controller terminal. Do not use broad cleanup commands without
checking unrelated networks such as the existing s1 bridge.

### Controller tests and evidence

- [Offline test commands and results](docs/verification/rabiya-offline-tests.md):
  12 heap/Dijkstra tests and 11 flow-manager tests passed.
- [Live forwarding verification](docs/verification/rabiya-live-forwarding.md):
  one host pair's actual bidirectional path, a 12-second PacketIn
  observation on a1, and rule/record consistency after inactivity.

These live checks do not independently verify load-aware performance,
precise failure-recovery timing, or link restoration.

### Environment safety

Do not commit `.venv-mininet/`. The original system Mininet is Python 2;
use the isolated Python 3 interpreter shown above for this topology.

The setup script changes system packages/services and does not recreate
this complete VM setup. It is not required for the offline tests.
Do not run it blindly over a working environment.

Keep new runtime output separate from the committed experiment dataset.

### Controller integration reference

See [Rabiya controller interfaces](docs/RABIYA_CONTROLLER_INTERFACES.md) for graph methods, flow records, monitoring hooks and failure-handler integration.
