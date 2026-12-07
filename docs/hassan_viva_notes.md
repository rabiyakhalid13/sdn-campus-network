# Hassan's quick viva notes

These are short explanations of the parts assigned to Hassan. Use your own words in the viva and be ready to show the actual topology and experiment outputs.

**Q: What is Mininet?**  
Mininet is a network emulator. It creates virtual hosts, switches and links on one Linux machine so we can test a network without buying physical switches.

**Q: What did you implement?**  
I implemented the three-tier Mininet topology, the link bandwidth and delay settings, the traffic and failure experiment runner, and the scripts that save CSV results and generate graphs.

**Q: Why do we have three layers?**  
The core layer is at the top, the distribution layer connects the core to the access layer, and the access layer connects end hosts. This is a common hierarchical design for a campus network.

**Q: Why are there alternative paths?**  
They provide redundancy. If one link fails or becomes busy, the controller can select another available path between the hosts.

**Q: What does link-disjoint mean?**  
Two paths are link-disjoint when they do not share any inter-switch link. The example paths from `a1` to `a3` use different access, distribution and core links.

**Q: Why are bandwidth and delay different on each layer?**  
The values model the planned campus hierarchy. Access links are 10 Mbps, distribution-to-core links are 20 Mbps and the core-to-core link is 40 Mbps. The configured delay is 1 ms on host/access and access/distribution links, and 2 ms on the upper links.

**Q: What is OpenFlow 1.3 doing here?**  
It is the protocol used by the controller to communicate with and program the Open vSwitch switches. The Mininet topology connects each switch to the remote controller.

**Q: What is the difference between ping and iperf3?**  
Ping sends small test packets and reports round-trip time and packet loss. iperf3 generates traffic and reports throughput; in UDP mode it can also report lost datagrams.

**Q: What happens in S1?**  
We send one 2 Mbps UDP flow from h1 to h5 and run ping at the same time. We record delay, throughput and loss for both routing policies.

**Q: What happens in S2?**  
We send two 8 Mbps UDP flows. The second starts five seconds after the first. This creates a high-load condition so we can compare maximum link utilization, throughput and packet loss.

**Q: What happens in S3?**  
We send one 5 Mbps UDP flow for 30 seconds, ping every 10 ms, and disable a link at 10 seconds. We measure the ping gap and throughput around the failure. We repeat this for access-to-distribution and distribution-to-core failures.

**Q: What happens in S4?**  
We run ping and TCP iperf with zero failed links and then one failed link. The network must remain connected. We compare delay and throughput.

**Q: Why do we save CSV files?**  
CSV files keep the measurements in a structured format. The analysis script can calculate means and standard deviations and regenerate the graphs from the raw runs.

**Q: Did you implement the Ryu controller?**  
No. The controller core is Rabiya's responsibility, while Dinnar is responsible for monitoring and failure recovery. My part provides the Mininet network and the experiment environment that connect to those modules.

**Important:** The actual topology and live measurements must be demonstrated from the shared Ubuntu VM. The offline topology validator is not a substitute for a successful `pingall` or a working controller demo.
