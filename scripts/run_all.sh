#!/usr/bin/env bash
# Run the required scenarios for both routing policies.
# Example:
#   sudo -E env CONTROLLER_CMD='ryu-manager path/to/controller_app.py' bash scripts/run_all.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script as root because Mininet needs network namespace privileges."
  echo "Example: sudo -E env CONTROLLER_CMD='ryu-manager path/to/controller_app.py' bash scripts/run_all.sh"
  exit 1
fi

if [[ -z "${CONTROLLER_CMD:-}" ]]; then
  echo "Set CONTROLLER_CMD to the command that starts the group's Ryu application."
  echo "The runner will set SDN_POLICY, SDN_RUN_ID and SDN_STATS_CSV for each run."
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-${ROOT}/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then PYTHON="python3"; fi
RUNS="${RUNS:-5}"
DURATION="${DURATION:-30}"

run_one() {
  "$PYTHON" experiments/run_scenario.py \
    --scenario "$1" --policy "$2" --trial "$3" \
    --duration "$DURATION" --controller-command "$CONTROLLER_CMD" \
    "${@:4}"
}

for policy in hop load; do
  echo "===== Policy: ${policy} | S1 normal operation ====="
  for ((trial=1; trial<=RUNS; trial++)); do
    run_one S1 "$policy" "$trial"
  done

  echo "===== Policy: ${policy} | S2 high load ====="
  for ((trial=1; trial<=RUNS; trial++)); do
    run_one S2 "$policy" "$trial"
  done

  echo "===== Policy: ${policy} | S3 access-to-distribution failures ====="
  for ((trial=1; trial<=5; trial++)); do
    run_one S3 "$policy" "$trial" --failure-at 10 --failure-link a1-d1
  done

  echo "===== Policy: ${policy} | S3 distribution-to-core failures ====="
  for ((trial=1; trial<=5; trial++)); do
    run_one S3 "$policy" "$trial" --failure-at 10 --failure-link d1-c1
  done

  echo "===== Policy: ${policy} | S4 with zero failed links ====="
  for ((trial=1; trial<=RUNS; trial++)); do
    run_one S4 "$policy" "$trial" --failed-links 0
  done

  echo "===== Policy: ${policy} | S4 with one failed link ====="
  for ((trial=1; trial<=RUNS; trial++)); do
    run_one S4 "$policy" "$trial" --failed-links 1 --failure-link a1-d1
  done
done

"$PYTHON" experiments/analyze_results.py
