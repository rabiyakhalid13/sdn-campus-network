# References and externally sourced components

The final report's submission-readiness supplement uses the following numbered references. These identify protocol/tool foundations, not proof that the team's measured results hold on another machine.

1. Open Networking Foundation. *OpenFlow Switch Specification, Version 1.3.0*, ONF TS-006, 2012. https://opennetworking.org/wp-content/uploads/2014/10/openflow-spec-v1.3.0.pdf — flow tables, PacketIn/Out, PortStatus, FlowRemoved and barriers.
2. Ryu project. *Ryu 4.34 documentation: Getting Started*. https://ryu.readthedocs.io/en/latest/getting_started.html — Python controller application framework and supported protocols. The upstream documentation now warns that Ryu is not currently maintained; the project retains its approved Ryu stack for the isolated lab instead of claiming current production support.
3. Mininet project. *Mininet Walkthrough*. https://mininet.org/walkthrough/ — host/switch emulation, remote controllers, CLI traffic and link down/up operations.
4. Open vSwitch project. *ovs-ofctl manual*. https://www.openvswitch.org/support/dist-docs/ovs-ofctl.8.html — inspecting OpenFlow tables and control messages.
5. ESnet. *iperf3 documentation*. https://software.es.net/iperf/ — TCP/UDP traffic generation and JSON measurement output.
6. E. W. Dijkstra. “A note on two problems in connexion with graphs.” *Numerische Mathematik* 1, 269–271, 1959. https://doi.org/10.1007/BF01386390 — shortest-path algorithm background.

## Student-written versus external functionality

Student project modules implement the topology specification, graph/host state, custom min-heap and Dijkstra search, policy functions, route/rule management, counter-delta calculations, failure-event integration, terminal view, experiment orchestration and analysis. Contribution ownership is stated in the report. Ryu supplies event dispatch, packet/OpenFlow representations and LLDP topology discovery; Open vSwitch supplies the actual forwarding dataplane; Mininet supplies emulated hosts/links; Linux supplies networking namespaces and traffic control; ping and iperf3 generate/measure traffic. pandas and Matplotlib provide aggregation/plotting, not the routing algorithm.

The custom Dijkstra implementation is not Ryu's shortest-path implementation and is not a call to NetworkX. Use of external APIs and protocol ideas is credited above. This review does not certify line-by-line authorship or a license for any copied snippets: each member must confirm the origin and attribution of code they introduced. Do not remove upstream notices from external code.

The submission-review report supplement, slide draft and helper fixes were prepared with AI assistance. Group members should review them, verify them on the demo machine, understand the changes and disclose assistance in the format required by course policy. AI-generated material is not independent experimental evidence.
