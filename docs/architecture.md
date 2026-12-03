# System architecture

## Topology

The Mininet topology has three tiers:

| Tier | Nodes | Connections |
|---|---|---|
| Core | `c1`, `c2` | One link between the two core switches |
| Distribution | `d1`–`d4` | Every distribution switch connects to both core switches |
| Access | `a1`–`a4` | Each access switch connects to two distribution switches |
| Hosts | `h1`–`h8` | Two hosts connect to each access switch |

This yields 10 switches, 8 hosts, 17 switch-to-switch links (1 core, 8
core-to-distribution, and 8 distribution-to-access), and 8 host links. Access
switches `a1` and `a2` attach to `d1` and `d2`; `a3` and `a4` attach to `d3`
and `d4`. Link bandwidth and delay should be declared in topology
configuration rather than embedded in routing logic.

## Components and ownership

The planned package boundaries separate network events from graph algorithms
and experiment orchestration:

| Package | Responsibility |
|---|---|
| `controller/` | Ryu application lifecycle, OpenFlow messages, packet-in handling, and flow installation |
| `topology/` | Mininet topology construction, discovered graph, and host-to-switch/port mapping |
| `routing/` | Hop-count and load-aware shortest path algorithms |
| `monitoring/` | Port-stat polling, utilization state, and terminal status output |
| `recovery/` | Link-state changes, invalidation of affected routes, and restoration |
| `experiments/` | Traffic generation, failure injection, measurements, and analysis |

## Controller event flow

1. On switch features, negotiate/use OpenFlow 1.3 and request port
   descriptions.
2. Consume topology discovery events and maintain a graph of switch links.
   Track host locations from packet-in observations.
3. For an unknown destination, calculate a path using the selected routing
   policy and install forwarding entries along it in both directions.
4. Poll port counters at a configurable interval. Convert byte/packet counter
   deltas into rates and utilization; do not treat cumulative counters as
   per-interval values.
5. On link-down or port-status change, mark the edge unavailable, find
   replacement routes for affected traffic, install new entries, and remove or
   expire stale entries.
6. Publish topology, active routes, utilization, and failure/recovery events
   through a terminal view.

## Routing model

Represent each inter-switch link as an edge with endpoints, source/destination
ports, capacity, current utilization, and operational state. Exclude down
edges from path calculation.

- **Hop-count policy:** each available edge has cost `1`.
- **Load-aware policy:** each edge cost is
  `1 + alpha * exp(beta * utilization_fraction)`, where utilization is bounded
  to `[0, 1]`; `alpha` and `beta` are configuration values.

Use a custom min-heap Dijkstra implementation as required by the proposal.
Keep the path algorithm independent of Ryu so it can be unit tested without a
Mininet or Open vSwitch installation. Define deterministic tie-breaking (for
example, by switch identifier) for repeatable results.

## State and module boundaries

The controller should own authoritative mutable network state: discovered
switches and links, host locations, port counters, calculated paths, and
failure timestamps. Routing receives a read-only graph snapshot and returns a
path; flow installation translates that path to per-switch output actions.
Monitoring updates measurements but should not directly install flows.

Keep controller configuration (policy, polling interval, utilization
parameters, and flow timeouts) outside the algorithm modules. Experiment
configuration should likewise hold traffic duration, offered load, scenario,
and repetition count.

## Testing strategy

- Unit tests: graph updates, counter-delta calculations, heap behavior,
  shortest-path results, unavailable-edge handling, and tie-breaking.
- Mininet integration tests: topology counts/connectivity, host reachability,
  flow installation, and link-down recovery.
- Experiment checks: validate that every run records its policy, scenario,
  seed/repetition, timestamps, and required metrics.

Mininet integration tests require the system Mininet/OVS environment; unit
tests for graph and routing logic should remain runnable without it.
