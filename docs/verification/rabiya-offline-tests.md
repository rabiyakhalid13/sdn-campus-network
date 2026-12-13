# Rabiya — Controller Offline Tests

Run these commands from the repository root.

## Custom min-heap and Dijkstra

```bash
PYTHONPATH="$PWD/src" python3 -m unittest discover -s tests -p test_dijkstra.py -v
```

Verified result: 12 tests passed.

Coverage includes heap ordering, equal-cost ties, shortest paths,
unreachable destinations, failed links, directional custom weights,
same/unknown endpoints, and invalid weights.

Evidence: rabiya-dijkstra-tests.txt

## Flow manager

```bash
PYTHONPATH="$PWD/src:$PWD/src/campus_sdn/controller" python3 -m unittest discover -s src/campus_sdn/controller -p test_flow_manager.py -v
```

Verified result: 11 tests passed.

Evidence: rabiya-flow-manager-tests.txt

These are offline tests. Flow-manager tests use fake datapaths.
They do not independently prove live OpenFlow forwarding,
PacketIn suppression, idle expiry, or real-network recovery.