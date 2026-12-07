#!/usr/bin/env python3
"""Run offline checks for the campus topology without Mininet or root access."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from campus_sdn.topology.validation import main

if __name__ == "__main__":
    main()
