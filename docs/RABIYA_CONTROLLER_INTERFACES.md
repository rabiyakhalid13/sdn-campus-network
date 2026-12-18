# Controller Interfaces — Rabiya

These notes describe the integrated controller interfaces.
They are Python methods, not shell commands or network API endpoints.

## 1. Switch identifiers and ports

Use integer datapath IDs:
- c1=1, c2=2
- d1=3, d2=4, d3=5, d4=6
- a1=7, a2=8, a3=9, a4=10

Topology configuration stores DPIDs as hexadecimal strings.
Convert using int(DPIDS[name], 16).

Switch-to-switch ports are learned through Ryu discovery.
Do not assume a switch ID equals its port number.

## 2. Graph

- switches: list of switch IDs.
- links: list of physical Link objects, including down links.
- neighbors: switch ID to list of direct neighbor IDs.
- util: (source DPID, destination DPID) to utilization fraction.

Methods:
- add_switch(id): records a switch if absent.
- add_link(a, b, port_a, port_b): records one physical cable.
- set_link_down(a, b): marks the physical cable down in either endpoint order.
- set_utilization(a, b, value): stores one direction's load.
- port_towards(a, b): returns a's local port toward directly connected b,
  or None if no cable record is found.
- count_switches(), count_links(): return recorded counts, not live-only counts.

Add switches before calling Graph.add_link.
Graph.add_link does not prevent duplicates itself; the Ryu event handler
handles duplicate discovery and restoration.
port_towards does not check link health.
Graph.set_utilization does not validate values itself.

Routing reads directional measurements from Graph.util,
not the simple Link.utilization field.

## 3. Routing

shortest_path(graph, source, destination, weight_fn=None)

Returns:
- List of integer switch IDs in source-to-destination order.
- [] for unknown endpoints or no available path.
- [source] when known source and destination are the same.

Default: every working link costs 1.
A custom weight function accepts (graph, current, neighbor)
and returns a finite, non-negative directed-link cost.

Policies:
- hop_count: constant cost 1.
- load_aware: exp(10 * utilization), with utilization clamped to 0..1.

Calculate forward and reverse routes separately because directional
utilization can differ. Calculating a path does not install it.

## 4. Host tracking

- learn(mac, switch_id, port): returns True for a new/changed location,
  otherwise False.
- get_location(mac): returns (switch_id, port), or None.
- remove(mac): returns True if an entry was removed, otherwise False.
- count_hosts(): returns the stored host count.

MAC addresses are normalized to lowercase.
Only learn host locations from validated host-facing ports.

## 5. Monitoring hook

controller.set_utilization(source_dpid, destination_dpid, value)

- Updates ONE direction.
- value must be a finite fraction from 0 to 1: 0.5 means 50%.
- Raises ValueError for invalid values or an unknown directed link.
- Does not calculate utilization or automatically move installed flows.

The monitor uses TX-byte deltas, actual elapsed time and configured capacity.

## 6. Flow lookup and record format

controller.lookup_flows_on_link(a, b)

Returns a list of record snapshots for paths crossing physical cable a-b,
in either direction.

Each record contains:
- cookie: integer identifying one directional path.
- source_mac, destination_mac: strings.
- path: tuple of integer DPIDs.
- remaining_switches: set of integer DPIDs.

One directional path cookie is shared across its switch rules.
A bidirectional host pair normally has two directional cookies.

Call lookup before invalidation if the affected records are needed.
The lookup is current state, not permanent flow history.

## 7. Failure and rerouting hooks

controller.handle_link_failure(a, b)

Marks the cable down, invalidates affected rules, and attempts to install
replacement routes for affected host pairs. Returns affected snapshots.
If there is no backup route, traffic cannot be restored by that attempt.

The integrated controller already calls this from PortStatus/LinkDelete.
Coordinate additional handlers to avoid duplicate recovery actions.

controller.request_reroute()

Invalidates installed routes and pending jobs; subsequent traffic can
trigger fresh path calculations. It does not proactively reinstall every
route and should not be called for every statistics sample.

Link restoration is confirmed through topology discovery.
LinkAdd does not itself rebalance established flows.

## 8. Flow installation and cleanup

FlowManager.install_bidirectional(
    forward, reverse, source_mac, destination_mac,
    source_port, destination_port
)

Returns two directional cookies.
Rules match IPv4 plus source/destination MAC addresses.
Rules are sent destination-to-source in each direction.
Idle timeout is 30 seconds; SEND_FLOW_REM is enabled.

The Ryu controller uses barrier replies before releasing the triggering
packet. Sending FlowMods alone is not installation confirmation.

On a known FlowRemoved event, the current implementation retires the
remaining rules and record for that directional path rather than keeping
a partially installed path record.

## 9. Policy selection and statistics output

When started by the experiment runner:
- SDN_POLICY=hop selects hop_count.
- SDN_POLICY=load selects load_aware.
- SDN_STATS_CSV sets the utilization CSV path.

These override the standalone settings:
- CAMPUS_ROUTING_POLICY=hop_count or load_aware
- CAMPUS_UTILIZATION_CSV

CAMPUS_DASHBOARD=1 enables the terminal dashboard.
Set the same OpenFlow port in Ryu and the topology.

## 10. Process boundary and verification scope

These methods belong to the running controller instance.
A separate script cannot call them across processes without an
additional agreed communication mechanism. Use the Ryu application/event
context for integrated calls.

See verification/rabiya-offline-tests.md and
verification/rabiya-live-forwarding.md for recorded checks.
These notes describe interfaces, not proof that all failure/performance
requirements have passed.

## Submission-review additions

`handle_link_failure(switch1, switch2, event_source="direct")` accepts an optional
event-source label; existing two-argument callers remain valid. A physical up-to-down
transition opens one `RECOVERY_EVENT` JSON record. PortStatus/LinkDelete duplicates
do not open another interval. A confirmed event is emitted only after all installation
barriers reply. `unaffected`, `no_route`, `install_failed` and `cancelled` are not
successful repairs. Logs include epoch timestamps and a monotonic elapsed interval.
The terminal view refreshes every two seconds. See SETUP_AND_DEMO.md for a fresh
side-by-side ping/controller measurement command. These additions do not retroactively
measure the supplied 60 trials.

### Experiment CSV contract (retained after preparation-note cleanup)

The runner sets `SDN_RUN_ID` (label), `SDN_RESULTS_DIR` (per-run log directory),
`SDN_POLICY=hop|load`, and `SDN_STATS_CSV` (utilization destination). The controller
currently consumes the policy and stats destination; do not assume it consumes
the two labeling variables. Utilization rows use the schema
`timestamp,src_switch,src_port,dst_switch,dst_port,utilization`, with epoch timestamps
and utilization fractions in [0,1]. The runner selects samples in the iperf
measurement window (the intersection of both transfers for S2). An absent CSV
remains missing; no in-window samples cause an explicit error. Historical results
are not automatically rewritten. `injection.json` retains the simple PR11 format;
`failure_injection.json` retains the detailed request bracket used by
`experiments/compare_recovery.py`.
