# Reproducing the experiment measurements

Run commands from the team repository root. Keep the laptop batch in results/raw and results/controller_stats. Use a clean working copy for installation or another full batch.

## Verify the 60 original trials

Run `python3 -B experiments/verify_windows.py` with standard Python 3. It reads the traffic JSON and controller CSV for each accepted run, checks all 70 published flow rows and writes results/supplemental/windows.csv.

Start at the iperf3 millisecond timestamp divided by 1,000 and add the receiver duration to obtain the end. For two flows use the later start and earlier end. Count directional samples whose timestamps fall inside these inclusive bounds, then multiply the maximum fraction by 100. A sampled interval can straddle a boundary. Older iperf3 3.7 uses whole-second start times and a combined sum, so its supplemental traffic windows have lower precision.

## Original experiment laptop

The [inventory](environment.txt) and README identify Ubuntu 26.04.1, Python 3.14.4 for Mininet 2.3.0, OVS 3.7.1, iperf3 3.20 and separate Python 3.9.25 for Ryu. The original transitive package versions are incomplete. The reconstruction steps below assume both Python versions are installed. Verify on the laptop before a repeat.

```bash
sudo apt-get update
sudo apt-get install mininet openvswitch-switch iperf3 python3-venv python3-dev build-essential
sudo systemctl enable --now openvswitch-switch
/usr/bin/python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install pandas==2.3.3 matplotlib==3.11.2
python3.9 -m venv .venv/controller
.venv/controller/bin/python -m pip install 'pip<25' setuptools==67.6.1 wheel
.venv/controller/bin/python -m pip install --no-build-isolation ryu==4.34 eventlet==0.30.2 dnspython==1.16.0
.venv/bin/python -c 'import mininet, pandas, matplotlib'
.venv/controller/bin/ryu-manager --version
mn --version
ovs-vsctl --version
iperf3 --version
sudo .venv/bin/python experiments/run_scenario.py --scenario S1 --policy hop \
  --results-dir results/repeat \
  --controller-command "$PWD/.venv/controller/bin/ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py"
```

The full laptop launcher writes formal results. Reserve it for an independent checkout with empty output directories.

## Supplemental checks on Hassan's Ubuntu VM

Ubuntu 20.04.6, Python 3.8.10, OVS 2.13.8, system Mininet 2.2.2 for mnexec, Python Mininet 2.3.0.dev6, iperf3 3.7 and Ryu 4.34. The prepared VM used local Ubuntu iperf3 packages. These equivalent setup steps use apt. Fresh installation remains untested. Rabiya's separate forwarding setup uses .venv-mininet and port 6655 as documented in the README.

```bash
sudo apt-get update
sudo apt-get install mininet openvswitch-switch iperf3 python3-dev python3-pip build-essential iputils-ping
sudo systemctl start openvswitch-switch
python3 -m pip install --user ryu==4.34 eventlet==0.30.1 dnspython==1.16.0 greenlet==3.1.1
python3 -m pip install --target .deps mininet==2.3.0.dev6 setuptools==75.3.4
PYTHONPATH="$PWD/.deps" python3 -c 'from mininet.net import VERSION; print(VERSION)'
"$HOME/.local/bin/ryu-manager" --version
iperf3 --version
python3 -B scripts/validate_topology.py
```

Leave port 6655 free. Each supplemental run starts a fresh controller. The observer inherits the team's controller, records the first transition of an up link to down and timestamps successful completion of the replacement barriers. It records both route directions.

```bash
for scenario in S3 S2; do
  for policy in hop load; do
    sudo env PYTHONPATH="$PWD/.deps:$HOME/.local/lib/python3.8/site-packages" \
      python3 -uB experiments/run_scenario.py --supplemental \
      --scenario "$scenario" --policy "$policy" --controller-port 6655 \
      --controller-command "$HOME/.local/bin/ryu-manager --observe-links --ofp-tcp-listen-port 6655 experiments/observe_trial.py" || exit 1
  done
done
```

Wait 33 seconds for preflight rules to expire (30-second idle timeout). The runner handles this automatically. S3 chooses the first link of the confirmed h1-to-h5 path and records the injection command time separately. S2 requires two busy samples before h2 starts and a new h2-to-h6 installation after its launch. Inspect results/supplemental/raw for the events, ping replies and comparison CSVs. Keep these separate from the formal batch.
