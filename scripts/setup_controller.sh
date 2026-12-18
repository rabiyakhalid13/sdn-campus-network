#!/usr/bin/env bash
# Isolated, opt-in controller environment. Does not install/change system Python.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON_BIN="${1:-python3.9}"
ENV_DIR="${2:-.venv-controller}"
if [[ -e "$ENV_DIR" ]]; then
  echo "Refusing to overwrite $ENV_DIR. Use the existing environment or choose a new path." >&2
  exit 1
fi
"$PYTHON_BIN" -c 'import sys; assert sys.version_info[:2] == (3, 9), "Use Python 3.9 (reviewed with 3.9.25)"'
"$PYTHON_BIN" -m venv "$ENV_DIR"
"$ENV_DIR/bin/python" -m pip install 'pip==24.0' 'setuptools==58.0.4' 'wheel==0.43.0'
"$ENV_DIR/bin/python" -m pip install --no-build-isolation -r requirements-controller-py39.txt
"$ENV_DIR/bin/ryu-manager" --version
"$ENV_DIR/bin/python" scripts/run_tests.py --require-ryu
