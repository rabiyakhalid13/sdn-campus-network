#!/usr/bin/env bash
# Run on the laptop from an administrator terminal after installing the host packages.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHON="$PWD/.venv/bin/python"
export PATH="$PWD/.venv/controller/bin:$PATH"
export CAMPUS_DASHBOARD=1
export MPLBACKEND=Agg
export CONTROLLER_CMD="ryu-manager --observe-links --ofp-tcp-listen-port 6653 src/campus_sdn/controller/ryu_controller.py"

if (( EUID != 0 )); then
    echo "Run with sudo so Mininet can create virtual links." >&2
    exit 1
fi
"$PYTHON" -c 'import mininet, pandas, matplotlib'
ryu-manager --version
ovs-vsctl show
iperf3 --version
bash scripts/check_environment.sh

# The demo gets its own output folder so it cannot bias the 60-trial comparison.
demo_dir="results/demo/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$demo_dir"
"$PYTHON" experiments/run_scenario.py --scenario S3 --policy hop \
    --failure-link a1-d1 --results-dir "$demo_dir" \
    --controller-command "$CONTROLLER_CMD" | tee "$demo_dir/console.log"
grep -F "Recovery confirmed" "$demo_dir"/raw/*/controller.log
RUNS=5 DURATION=30 bash scripts/run_all.sh
