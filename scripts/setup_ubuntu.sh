#!/usr/bin/env bash
# Prepare the shared Ubuntu VM for Hassan's Mininet topology and analysis scripts.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$ROOT"

sudo apt-get update
sudo apt-get install -y \
  git mininet openvswitch-switch iperf3 \
  python3 python3-pip python3-venv

sudo systemctl enable --now openvswitch-switch

python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-analysis.txt

python3 scripts/validate_topology.py

printf "\nEnvironment packages installed. The Ryu controller is supplied by the controller-team member.\n"
echo "Run the topology with: sudo .venv/bin/python src/campus_sdn/topology/mininet_topology.py --controller-ip 127.0.0.1"
