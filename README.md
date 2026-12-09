# SDN Campus Network

A Mininet/Open vSwitch campus-network testbed controlled by a custom Ryu
OpenFlow 1.3 application. The project compares hop-count routing with
load-aware routing and measures recovery from link failures.

## Current repository status

- **Rabiya:** initial controller graph and Dijkstra modules are present under
  `src/campus_sdn/controller/` (`network_graph.py`, `dijkstra.py`). The Ryu
  application and flow installation still need to be added/integrated.
- **Muhammad Hassan:** Mininet topology, offline topology checks, experiment
  runner, result analysis, setup scripts and Hassan's report/viva notes are
  included in this working tree.
- **Dinnar:** monitoring, failure handling and controller status-view modules
  remain to be integrated.

The live experiment runner depends on the completed group controller and on
Dinnar's agreed utilization-statistics CSV. Offline topology/parser tests do
not require Mininet or Ryu.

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
├── config/                       # Shared configuration files (to be added)
├── docs/                         # Architecture, experiments and member notes
├── src/campus_sdn/
│   ├── controller/               # Ryu app, graph and Dijkstra modules
│   ├── topology/                 # Hassan's Mininet topology and topology config
│   ├── routing/                  # Routing policy integration
│   ├── monitoring/               # Port statistics and terminal status view
│   └── recovery/                 # Link-failure handling and path restoration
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

## Install and verify Hassan's offline components

Run these commands in the shared Ubuntu VM from the repository root:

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

On the shared VM, launch the controller for an individual trial:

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
trials per policy. Do not submit placeholder or invented measurements; run the
experiments on the shared environment and retain the generated raw files.

```bash
sudo -E env CONTROLLER_CMD='ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py' \
  bash scripts/run_all.sh
python3 experiments/analyze_results.py
```

The analysis script saves tables under `results/raw/` and figures under
`results/reports/figures/`. The S2 maximum-utilization chart requires real port
statistics from Dinnar's module.

## Collaboration workflow

Each member should work on a separate branch and open a pull request for review.
Hassan's branch can be named `hassan-topology`. Do not push directly to `main`
unless the group explicitly agrees. See the member-specific notes in `docs/`.

## Important items for the group to agree

1. The approved proposal uses `weight = exp(alpha * utilization)` with
   `alpha = 10`. The current `docs/architecture.md` describes a different
   expression (`1 + alpha * exp(beta * utilization)`). Agree which formula is
   authoritative before combining the load-aware policy implementations, and
   update the documentation together.
2. Confirm the exact Ryu application startup command and the policy-selection
   interface.
3. Confirm Dinnar's utilization CSV column names and units. Hassan's runner
   currently expects a `utilization` field as a fraction from 0 to 1 or as a
   percentage.
4. Test the setup on the exact shared Ubuntu VM image before collecting final
   measurements.

## References and design documents

- [System architecture](docs/architecture.md)
- [Experiment plan](docs/experiments.md)
- [Hassan integration contract](docs/HASSAN_INTEGRATION.md)
- [Hassan report contribution](docs/hassan_report_section.md)
- [Hassan task checklist](docs/hassan_task_checklist.md)
