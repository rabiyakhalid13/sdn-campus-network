# Muhammad Hassan (Member 2) - task checklist

| Assigned task | Status in this package | What still needs to happen |
|---|---|---|
| Shared Ubuntu environment | Setup and version-capture scripts prepared | Run setup on the group's Ubuntu VM, agree exact Python/Ryu/Mininet versions, and share the same VM image/snapshot |
| Git repository | Folder structure and branch instructions prepared | Create/use the group's actual GitHub repository and push this folder to your own branch |
| Mininet topology (F1) | Topology code and offline validator prepared | Run with the group's Ryu controller and verify `pingall` has 0% loss |
| Experiment runner (F9) | S1–S4 traffic and failure automation prepared | Integrate the controller command/policy selection and run the tests on Ubuntu |
| Experiment results | CSV collection and raw-log saving prepared | Generate real measurements; S2 utilization needs Dinnar's statistics CSV |
| Analysis and graphs | Analysis script and graph generation prepared | Run after the experiment CSVs contain real results |
| Report assembly | Hassan's report-section draft prepared | Replace all `To be measured` cells with generated values and combine everyone's sections into the final group report |
| Demo | Hassan's demo checklist and viva notes prepared | Rehearse with Rabiya and Dinnar using the working group controller |

## Do not mark these complete too early

- Offline topology validation proves that the topology definition has the expected counts and the example alternative paths. It does not prove that the live Mininet topology connects successfully.
- The scenario scripts are prepared but have not been run on the group's Ubuntu VM in this package.
- Empty/missing result data is not a measured result. Do not fill report tables with guessed values.
- The final demo requires Rabiya's controller and Dinnar's monitoring/recovery modules as well as Hassan's topology and experiments.
