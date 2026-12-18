#!/usr/bin/env bash
# Record installed versions so all three members can use the same VM setup.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT="${1:-${ROOT}/results/environment-$(date +%Y%m%d_%H%M%S).txt}"
mkdir -p "$(dirname "$OUTPUT")"

{
  echo "Capture date: $(date -Is)"
  echo
  echo "Ubuntu:"
  if [[ -f /etc/os-release ]]; then cat /etc/os-release; else echo "Unknown"; fi
  echo
  echo "Python:"
  python3 --version 2>&1 || true
  if [[ -x "${ROOT}/.venv/bin/python" ]]; then
    "${ROOT}/.venv/bin/python" --version 2>&1 || true
  fi
  echo
  echo "Mininet:"
  mn --version 2>&1 || true
  echo
  echo "Open vSwitch:"
  ovs-vsctl --version 2>&1 | head -n 2 || true
  echo
  echo "iperf3:"
  iperf3 --version 2>&1 | head -n 1 || true
  echo
  echo "Ryu:"
  if command -v ryu-manager >/dev/null 2>&1; then ryu-manager --version 2>&1 || true; else echo "Not found in PATH; record the controller venv version separately."; fi
} > "${OUTPUT}"

echo "Environment details written to ${OUTPUT}"
