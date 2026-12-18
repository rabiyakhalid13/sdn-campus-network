# Integration contract for the three group members

The topology, experiment runner, controller and monitoring modules are integrated in main. The project plan assigns the controller core to Rabiya and the statistics monitor/failure handler to Dinnar. The following small interface keeps the three parts compatible without duplicating their code.

## 1. Rabiya: policy selection

When `experiments/run_scenario.py` starts the controller using `--controller-command`, it supplies these environment variables:

| Variable | Meaning |
|---|---|
| `SDN_POLICY` | `hop` for the baseline or `load` for the load-aware policy |
| `SDN_RUN_ID` | Unique ID for this experiment run |
| `SDN_RESULTS_DIR` | Folder for this run's logs |
| `SDN_STATS_CSV` | CSV file where Dinnar's monitor should write utilization samples |

The controller should read `SDN_POLICY` once at startup. The hop policy uses weight 1 for every active link. The load-aware policy uses `exp(alpha * utilization)` with alpha initially 10. A failed link must not be selected. The controller must listen on the remote OpenFlow port configured in Mininet (default TCP 6653).

Example inside the controller startup code:

```python
import os

policy_name = os.environ.get("SDN_POLICY", "hop").lower()
if policy_name not in ("hop", "load"):
    raise ValueError("SDN_POLICY must be 'hop' or 'load'")
```

The integrated controller implements this contract: `SDN_POLICY=hop|load` maps to `hop_count|load_aware`, and `SDN_STATS_CSV` selects the utilization output. These experiment variables override the standalone CAMPUS settings. The example above illustrates validation; see the current controller for the complete mapping. Use the same port at both ends (Rabiya VM: 6655).

## 2. Dinnar: utilization CSV

The runner creates a unique destination path and exports it as `SDN_STATS_CSV`. Dinnar's monitor should create that CSV and append one row for each measured link direction. Use these exact column names:

```csv
timestamp,src_switch,src_port,dst_switch,dst_port,utilization
```

`utilization` should be a decimal fraction from 0.0 to 1.0. Each direction should be recorded separately, as required by the project plan. Flush rows while the experiment is running so the file is not empty if the controller exits unexpectedly.

The runner reads the maximum `utilization` value and converts it to a percentage for `summary.csv`. If the stats CSV is missing or empty, the utilization result stays blank; the analysis script will skip the S2 utilization graph rather than invent a value.

## 3. Link failure naming

The Mininet switch names are `c1`, `c2`, `d1`–`d4`, and `a1`–`a4`. Use the same names in controller logs. Hassan's default S3 failure candidates are:

- Access-to-distribution: `a1-d1`
- Distribution-to-core: `d1-c1`

The example baseline path in the proposal is `h1-a1-d1-c1-d3-a3-h5`, so these links are on that example path. Before each S3 policy/trial, confirm the selected link is on the active path shown by the controller. If not, pass another link from the actual active path with `--failure-link`.

## 4. Ownership boundary

- Hassan: Mininet topology, Ubuntu setup instructions, experiment traffic, failure injection, raw logs, CSV summary and plots.
- Rabiya: controller graph, host tracking, Dijkstra, policies, flow installation and flow records.
- Dinnar: port-statistics polling, utilization calculation, link failure detection/recovery and terminal controller view.

The components are merged. Rehearse the current build on the demo machine; offline tests alone do not certify a working live failure demo. See SETUP_AND_DEMO.md and SUBMISSION_CHECKLIST.md for remaining acceptance checks.
