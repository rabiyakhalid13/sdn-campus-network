# Hassan's demo checklist

## Before the demo

- [ ] Use the same Ubuntu VM/version set as the other group members.
- [ ] Start the group's Ryu controller on the agreed OpenFlow port.
- [ ] Start Mininet with the topology script.
- [ ] Run `pingall` and confirm 0% packet loss.
- [ ] Show that Mininet has 10 switches and 8 hosts.
- [ ] Show the 17 inter-switch links and the two alternative h1-to-h5 inter-switch paths.
- [ ] Confirm the controller's active path before selecting an S3 failure link.

## During the demo

- [ ] Start one normal UDP flow and show the ping/iperf output.
- [ ] Run or show the S2 high-load case with two UDP flows.
- [ ] Disable one link during an active S3 flow and show the controller's path update and ping recovery.
- [ ] Show S4 connectivity with zero and one failed link.
- [ ] Open `results/raw/summary.csv` and `results/raw/timeseries.csv`.
- [ ] Run `experiments/analyze_results.py` and open the generated graphs.

## Evidence to keep

- [ ] Topology `pingall` output.
- [ ] Controller log and active-path output.
- [ ] Raw iperf3 JSON and timestamped ping logs.
- [ ] S3 recovery measurements.
- [ ] CSV files, mean/standard-deviation table and graphs.

Screenshots support the demonstration, but the course instructions require a functioning implementation and measured results as well.
