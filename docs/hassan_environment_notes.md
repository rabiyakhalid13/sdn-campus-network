# Shared Ubuntu environment

The project plan assigns Hassan the shared VM/environment. All three members should test against the same Ubuntu VM image rather than installing different versions on separate machines.

## Initial setup

1. Agree on one Ubuntu release and one VM snapshot with Rabiya and Dinnar.
2. Run `bash scripts/setup_ubuntu.sh` from this repository.
3. Confirm `python3 scripts/validate_topology.py` passes.
4. Start the controller on the same VM and verify OpenFlow TCP port 6653 is reachable.
5. Run `bash scripts/check_environment.sh` and commit `docs/environment.txt` so everyone can see the exact installed versions.
6. Do not update Python, Ryu, Mininet or Open vSwitch independently after the shared versions are agreed.

The approved design uses Mininet 2.3 with Open vSwitch. The proposal does not state an exact Ryu or Python patch version, so the group must record the versions that actually work together. If Ryu has compatibility problems on the chosen Python, the project plan says to use Python 3.9 in a virtual environment or pin `eventlet` to 0.30.2. Coordinate this with Rabiya before locking the controller environment.

The `.venv` created by the setup script uses `--system-site-packages` so the virtual environment can also see Ubuntu's Mininet Python package. Use `.venv/bin/python` for Mininet and analysis commands after setup.
