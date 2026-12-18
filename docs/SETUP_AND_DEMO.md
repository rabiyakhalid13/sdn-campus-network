# Setup, main demonstration and fresh verification

Run shell commands from the repository root. Commands marked `mininet>` belong in the Mininet CLI (do not type the prefix). Internet and administrator access are required only for installation/live emulation. The code is IPv4/static-ARP focused; no GUI, production deployment or optional extension is claimed.

## 1. Choose the environment; do not reinstall a working VM

**Rabiya's existing VM:** use the README's `.venv-mininet/bin/python` and `$HOME/.local/bin/ryu-manager`, port **6655**. Keep the unrelated legacy `s1` bridge/controller on 6653 intact. No dependency reinstall is required for that working setup.

**Historical experiment laptop:** software versions are captured in `docs/environment.txt`. Its `.venv` and `.venv/controller` are not shipped. The laptop launcher assumes they already exist; it is NOT a clean installer. Do not rerun the 60-trial batch over the supplied results.

**Fresh dedicated Linux machine:** the isolated recipe below was checked for controller installation/imports and offline tests in a review sandbox using CPython 3.9.25. A full clean Ubuntu/Mininet/OVS live installation was NOT tested in that sandbox. Python 3.9 and the pinned Ryu/eventlet stack are legacy software: use an isolated, trusted lab environment, not an Internet-facing production server.

## 2. Isolated fresh setup (review first)

Prerequisites: Linux/Ubuntu, Git, a working **Python 3.9** interpreter with `venv`, Open vSwitch service, Mininet `mnexec`, `ip`, `tc`, `ping`, and iperf3. Do not replace `/usr/bin/python3`. If Python 3.9 is unavailable, use the working group VM or provision it separately with approval; do not install Ryu into an arbitrary newest Python.

On a **dedicated fresh Ubuntu machine only**, an administrator can review and run:

```bash
sudo apt-get update
sudo apt-get install git mininet openvswitch-switch iperf3 iproute2 iputils-ping
sudo systemctl enable --now openvswitch-switch
command -v mnexec
ovs-vsctl --version
iperf3 --version
python3.9 --version
```

Use the repository supplied in the submission, or clone it, then enter its root. Create a new controller environment (the script refuses to overwrite an existing directory):

```bash
bash scripts/setup_controller.sh python3.9 .venv-controller
```

The script pins pip 24.0 / setuptools 58.0.4 / wheel 0.43.0 before installing `requirements-controller-py39.txt` without build isolation. That requirements file is the exact controller-review environment, not a retrospective freeze of the laptop environment. The Python `ovs` library version is not the system Open vSwitch service version.

Create **a separate new** Python-3 Mininet environment if required; do not reuse/overwrite an existing environment:

```bash
python3.9 -m venv .venv-network
.venv-network/bin/python -m pip install 'mininet==2.3.0'
.venv-network/bin/python -c 'from mininet.net import Mininet; print("Mininet Python import OK")'
```

The pip Mininet package does not install `mnexec`, Open vSwitch, Linux traffic-control tools or system services; those must exist already. Analysis is optional for live forwarding:

```bash
python3 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r requirements-analysis.txt
```

## 3. Offline checks (no root or virtual switches)

```bash
python3 scripts/validate_topology.py
python3 scripts/run_tests.py
```

Without Ryu, controller-level recovery tests are explicitly skipped. To require their execution:

```bash
.venv-controller/bin/python scripts/run_tests.py --require-ryu
```

This runner includes BOTH `tests/` and the separately located 11-test flow-manager suite. Unit/mocked tests do not replace the live demonstration. Review evidence is in `docs/verification/submission-review-tests.txt`.

## 4. Two-terminal live demonstration (port 6655)

On the existing VM, substitute `$HOME/.local/bin/ryu-manager` for `.venv-controller/bin/ryu-manager` and `.venv-mininet/bin/python` for `.venv-network/bin/python` below. No other change is needed.

### Terminal 1: controller

```bash
RUN_DIR=$(mktemp -d /tmp/campus-demo-XXXXXX)
env -u SDN_POLICY -u SDN_STATS_CSV PYTHONPATH="$PWD/src" \
  CAMPUS_ROUTING_POLICY=hop_count CAMPUS_DASHBOARD=1 \
  CAMPUS_UTILIZATION_CSV="$RUN_DIR/utilization.csv" \
  .venv-controller/bin/ryu-manager --observe-links \
  --ofp-tcp-listen-port 6655 campus_sdn.controller.ryu_controller \
  2>&1 | tee "$RUN_DIR/controller.log"
```

### Terminal 2: topology

```bash
sudo .venv-network/bin/python src/campus_sdn/topology/mininet_topology.py \
  --controller-ip 127.0.0.1 --controller-port 6655
```

Wait until the controller reports 10 switches/17 links and every link is up. At `mininet>`:

```text
pingall
```

A first discovery/host-learning probe can be retried; require a subsequent `pingall` with **0% loss** before the demo. Start finite continuous traffic:

```text
h1 ping -n -i 0.2 -c 200 10.0.0.5 > /tmp/campus-demo-ping.txt &
```

Observe the active hop-count h1-h5 route on the dashboard. It should use a1-d1-c1-d3-a3 with the configured switch-ID tie-breaking. Confirm the path before selecting a link to fail. For this hop-count path:

```text
sh ovs-ofctl -O OpenFlow13 dump-flows a1
link a1 d1 down
```

Show the link-down event, a route avoiding that cable, and continuing ping replies:

```text
sh tail -n 10 /tmp/campus-demo-ping.txt
sh ovs-ofctl -O OpenFlow13 dump-flows a1
link a1 d1 up
```

Wait for LLDP rediscovery; link-up restores availability but does not proactively rebalance established routes. The dashboard refresh is now two seconds. Do not promise a specific recovery time before measuring it.

Exit Mininet with `exit`, let its cleanup finish, then Ctrl+C the controller. Let the finite ping finish if necessary; do not use broad `pkill`, delete the legacy bridge, or run `mn -c` on a machine with unrelated networks without permission.

## 5. Fresh S3 timing evidence, separate from the historical dataset

Stop the interactive campus demo first, leaving unrelated bridges untouched. For the existing VM:

```bash
sudo .venv-mininet/bin/python experiments/run_scenario.py \
  --scenario S3 --policy hop --trial 1 --duration 30 \
  --failure-link a1-d1 --controller-port 6655 \
  --results-dir results/fresh-verification \
  --controller-command "$HOME/.local/bin/ryu-manager --observe-links --ofp-tcp-listen-port 6655 campus_sdn.controller.ryu_controller"
```

For fresh environments substitute the absolute controller-venv path and the network-venv interpreter. No 60-trial rerun is required merely to demonstrate the instrumentation. Confirm that a1-d1 carried the intended flow immediately before failure in the controller route log.

Each new S3 run writes `failure_injection.json` with the link-configuration request's start/return epoch timestamps. The actual transition occurs within that bracket; the existing ping-gap boundary remains the request start for compatibility and is NOT an exact physical failure instant. Controller logs have `RECOVERY_EVENT` JSON records even when the dashboard is disabled. They record the first up-to-down notification, source, affected directions, and barrier-confirmed completion per host pair. Duplicate PortStatus/LinkDelete notifications do not create another interval. Unaffected/no-route/cancelled cases are not zero-time successful repairs.

Using the actual newly printed run ID (replace `<run_id>`):

```bash
python3 experiments/compare_recovery.py results/fresh-verification/raw/<run_id>
```

This prints ping reply gap and controller notification-to-barrier time side by side. The intervals measure different things: neither proves a physical-failure-to-delivery latency. The parser matches notification timestamps to the request bracket plus a one-second scheduling allowance; absent/unmatched events remain missing. Historical logs lack this structured metadata; do not invent a controller time for them.

## 6. Analyze supplied results without rerunning traffic

Use a separate extracted copy if you want to preserve byte-identical generated figures:

```bash
MPLBACKEND=Agg .venv-analysis/bin/python experiments/analyze_results.py
```

This regenerates tables/figures from supplied CSVs, not fresh network evidence. Historical limitations: preflight pings may have installed routes before the second S2 flow; the load-aware path did not cross the selected S3 failure in most trials; two S1 summary peaks include post-traffic samples. The report discusses the latter two. See the checklist for remaining scope-verification gaps.

## 7. Troubleshooting and provenance

- Ryu build errors on modern pip/setuptools: use the isolated pinned Python-3.9 recipe; do not upgrade the working VM blindly.
- 100% loss: check correct controller port, ten unique campus DPIDs, LLDP discovery and host-facing port classification. Preserve unrelated bridges.
- `Permission denied` creating interfaces: Mininet needs root; the controller does not.
- `Address already in use`: stop only your own campus controller or select a matching free port at both ends.
- `scripts/check_environment.sh` now writes to a new timestamped results file by default, preserving the historical `docs/environment.txt`. An explicit output argument overrides this.
- New raw logs may match Git ignore rules. Review and explicitly stage the intended evidence; do not `git add .` or force-add all results.
