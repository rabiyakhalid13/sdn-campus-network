#!/usr/bin/env python3
"""Run root tests AND the separately located flow-manager regression suite."""
import argparse
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src"),
                str(ROOT / "src/campus_sdn/controller")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-ryu", action="store_true",
                        help="Fail rather than skip if the Ryu runtime is unavailable")
    args = parser.parse_args()
    if args.require_ryu:
        try:
            from campus_sdn.controller.ryu_controller import CampusController
        except Exception as error:
            parser.exit(2, "Ryu runtime could not be imported: %s\n" % error)
    suite = unittest.TestSuite()
    for folder, pattern in ((ROOT / "tests", "test_*.py"),
                            (ROOT / "src/campus_sdn/controller", "test_flow_manager.py")):
        suite.addTests(unittest.TestLoader().discover(str(folder), pattern=pattern))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
