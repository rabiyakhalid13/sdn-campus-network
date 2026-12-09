# Report contribution: Topology, environment and experiments

> This is Hassan's report draft. Complete the result cells only after running the experiments on the shared Ubuntu VM. Do not report sample or expected values as measured results.

## 1. Topology implementation

The Mininet topology defines a three-tier design. It contains two core switches (`c1`, `c2`), four distribution switches (`d1`–`d4`), four access switches (`a1`–`a4`) and eight end hosts (`h1`–`h8`). There are 17 inter-switch links: one core-to-core link, eight distribution-to-core links and eight access-to-distribution links. Each access switch connects two hosts, giving eight host-to-access links.

The access and distribution layers are redundant. For example, traffic from `h1` to `h5` can use the inter-switch path `a1-d1-c1-d3-a3` or the alternative path `a1-d2-c2-d4-a3`. These two inter-switch paths do not share a link.

The initial link settings are shown below.

| Link type | Bandwidth | Delay |
|---|---:|---:|
| Host to access | 10 Mbps | 1 ms |
| Access to distribution | 10 Mbps | 1 ms |
| Distribution to core | 20 Mbps | 2 ms |
| Core to core | 40 Mbps | 2 ms |

All switches use OpenFlow 1.3 and connect to the Ryu controller over TCP. Static ARP entries are configured in Mininet to avoid blind ARP flooding in the looped topology. The topology script uses Mininet and Open vSwitch; the controller's routing and recovery decisions are implemented separately by the other group members.

## 2. Shared environment

The experiments are intended to run inside the shared Ubuntu virtual machine. The environment includes Mininet 2.3, Open vSwitch, Python 3, Ryu, `ping` and `iperf3`. The exact Ubuntu, Python, Ryu and Open vSwitch versions should be recorded in `docs/environment.txt` after the group confirms that the selected versions work together.

All members should use the same VM image and version set. This makes experiment results more consistent and reduces problems caused by different software versions. The topology is an emulation, so its timing measurements are not presented as measurements from physical campus hardware.

## 3. Experiment automation

The experiment runner starts the Mininet topology, performs a connectivity check, generates traffic, injects a link failure when required, and saves the raw measurements. `iperf3` is used for throughput and UDP packet-loss measurements. `ping` is used for round-trip delay and the ping-gap estimate of recovery time.

The two routing policies are compared under the same topology and traffic conditions:

- **Hop-count baseline:** every active link has weight 1.
- **Load-aware:** the controller uses the measured link utilization in its weight calculation. Each available direction has weight `exp(10 * utilization_fraction)`.

The scenarios are:

| Scenario | Test setup | Measurements |
|---|---|---|
| S1: Normal operation | One 2 Mbps UDP flow from h1 to h5 plus ping | Delay, throughput and packet loss |
| S2: High load | Two 8 Mbps UDP flows, h1 to h5 and h2 to h6; the second starts 5 seconds after the first | Maximum link utilization, throughput and packet loss |
| S3: Link failure and recovery | One 5 Mbps UDP flow from h1 to h5 for 30 seconds; ping every 10 ms; a link is disabled at 10 seconds. Repeat for access-to-distribution and distribution-to-core links | Recovery time, packet loss and throughput per second |
| S4: Increasing failures | Ping and TCP iperf with zero and one failed link while keeping the network connected | Delay and throughput versus the number of failed links |

The final project plan narrows S3 to five trials per failure type and S4 to zero or one failed link. The experiment batch script follows these final scope decisions.

## 4. Results and analysis

Offline validation confirmed the configured counts of 10 switches, 8 hosts,
17 inter-switch links and 8 host links, plus two link-disjoint example paths
between h1 and h5. These checks validate the topology definition. Live packet
loss, throughput, utilization and recovery time still require shared-VM trials.


The runner saves one-second `iperf3` interval data in `results/raw/timeseries.csv` and a summary of each flow in `results/raw/summary.csv`. Raw `iperf3` JSON, ping output and controller logs are stored in a separate folder for each run. Dinnar's controller statistics monitor supplies the maximum link-utilization measurements through the CSV interface documented in `docs/HASSAN_INTEGRATION.md`.

After all required runs are complete, the analysis script calculates mean and standard deviation and generates the planned graphs. The following table should be populated from the generated comparison CSV.

| Scenario / metric | Hop-count mean ± SD | Load-aware mean ± SD |
|---|---:|---:|
| S1 throughput (Mbps) | To be measured | To be measured |
| S1 packet loss (%) | To be measured | To be measured |
| S1 mean RTT (ms) | To be measured | To be measured |
| S2 maximum utilization (%) | To be measured | To be measured |
| S2 throughput (Mbps) | To be measured | To be measured |
| S2 packet loss (%) | To be measured | To be measured |

For S3, report the measured recovery gap for each failed-link type and include the throughput-per-second graph with the failure instant marked. For S4, report measured delay and throughput for zero and one failed link. Explain any unexpected results and limitations. Do not state that load-aware routing performs better unless the measured results support that conclusion.

## 5. Limitations

The network is emulated inside one virtual machine, and the results depend on the VM's CPU and software environment. Port utilization is updated at the controller's polling interval, so it may lag behind a sudden traffic change. The ping-gap method uses 10 ms ping intervals and therefore has limited time resolution. These limitations should be included when interpreting the measurements.
