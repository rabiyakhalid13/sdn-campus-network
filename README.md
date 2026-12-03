# SDN Campus Network

A Mininet/Open vSwitch campus-network testbed controlled by a custom Ryu
OpenFlow 1.3 application. The project is designed to compare hop-count routing
with load-aware routing and measure recovery from link failures.

> **Status:** This repository currently contains the project design and planned
> layout. Runtime modules, setup scripts, and experiment commands are not
> implemented yet.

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
├── config/                  # Controller and experiment settings
├── docs/
│   ├── architecture.md      # Components, topology, routing, and event flow
│   └── experiments.md       # Scenario matrix, metrics, and result format
├── src/campus_sdn/
│   ├── controller/          # Ryu app, OpenFlow events, and flow installation
│   ├── topology/             # Graph model and Mininet topology
│   ├── routing/              # Hop-count and load-aware path algorithms
│   ├── monitoring/           # Port statistics and terminal status view
│   └── recovery/             # Link-failure handling and path restoration
├── experiments/
│   ├── scenarios/            # S1–S4 scenario definitions
│   ├── run_experiment.py     # Repeatable experiment entry point
│   └── analyze_results.py    # CSV aggregation and plots
├── tests/                    # Unit tests and Mininet integration tests
└── results/
    ├── raw/                  # Per-run measurements (generated)
    └── reports/              # Aggregated tables and plots
```

See [the architecture](docs/architecture.md) for component boundaries and
topology details, and [the experiment plan](docs/experiments.md) for evaluation
and output conventions.

## Planned implementation order

1. Define and test the topology and graph representation.
2. Implement hop-count routing and OpenFlow rule installation.
3. Add port-stat polling and utilization-aware route selection.
4. Add link-failure detection, rerouting, and the terminal view.
5. Automate S1–S4, collect measurements, and generate reports.

The project targets Python 3, Mininet, Open vSwitch, Ryu, and OpenFlow 1.3.
Ryu and Python version compatibility, along with exact dependency versions,
must be pinned when implementation begins.
