# Hassan’s supplemental experiment checks

13 December 2026, team base ee41134. Four fresh VM runs were saved under [results/supplemental](../../results/supplemental/). Each second preflight received 56/56 replies. These checks are separate from the 60 laptop trials. [Environment and commands](../hassan_environment_notes.md)

## S3 recovery during h1 to h5 traffic

Each trial ran a 5 Mbps UDP client with 10 ms ping probes. After 10 seconds, the runner selected the first access uplink on the latest confirmed forward route. Both directions traversed a1–d1 before injection. In each run one successful replacement for this host pair followed the down event. Replies continued after confirmation.

| Policy | Forward before | Reverse before | Forward after | Reverse after |
|---|---|---|---|---|
| Hop | a1-d1-c1-d3-a3 | a3-d3-c1-d1-a1 | a1-d2-c1-d3-a3 | a3-d3-c1-d2-a1 |
| Load | a1-d1-c2-d3-a3 | a3-d3-c2-d1-a1 | a1-d2-c1-d4-a3 | a3-d4-c1-d2-a1 |

| Run and timestamp file | Handler to last barrier (ms) | Ping gap at command (ms) | Largest nearby gap (ms) |
|---|---:|---:|---:|
| [Hop](../../results/supplemental/raw/S3_hop_r01_20261213_190154/comparison.csv) | 12.13 | 18.81 | 76.59 |
| [Load](../../results/supplemental/raw/S3_load_r01_20261213_190317/comparison.csv) | 505.86 | 16.52 | 667.50 |

The injection epoch is taken immediately before the Mininet command. The experiment observer timestamps the first down handler for an up link and completion after the replacement barriers. This includes observer overhead. The team controller at ee41134 has barrier handling but lacks Dinnar’s requested precision timing export. Repeat this comparison using his export once available.

The ping gap uses the last reply before injection and the first afterward. For the largest nearby gap we considered adjacent reply intervals intersecting the window from injection through 100 ms after confirmation. In the load run a reply arrived 6.19 ms after injection, well before detection. The short gap at injection missed the interruption.

## S2 controlled policy comparison

After 33 seconds of idle time, h1 sent 8 Mbps to h5. The runner required two consecutive uplink readings of at least 50% after startup and a latest sample no more than two seconds old. At about five seconds it started h2 to h6 at 8 Mbps. Fresh h2-to-h6 installation acknowledgements occurred 38.65 ms and 33.20 ms after launching the second client. Both clients ran for 30 seconds.

| Run | First two qualifying samples used (%) | h1 to h5 | h2 to h6 | Peak (%) | UDP loss by flow (%) |
|---|---|---|---|---:|---|
| [Hop](../../results/supplemental/S2-hop.txt) | 80.80, 84.06 | a1-d1-c1-d3-a3 | a1-d1-c1-d3-a3 | 99.55 | 30.50, 39.42 |
| [Load](../../results/supplemental/S2-load.txt) | 82.64, 82.27 | a1-d2-c1-d4-a3 | a1-d1-c2-d3-a3 | 88.57 | 0, 0 |

The second flow avoided the busy uplink under load-aware routing in this pair. One run per policy cannot establish a general advantage. The older VM iperf3 reports sender rates in its combined UDP totals. The peaks use the overlap of its reported intervals, which may include draining after sending finishes. Each raw directory includes the controller events and iperf3 output.

## S1 corrections and original results

The [window audit](../../results/supplemental/windows.csv) reproduced every published peak across 60 runs and 70 rows. In S1 hop trials 3 and 5, excluding samples after receiver completion changes the full-log 100% readings to 21.16% and 21.12%. The first 100% readings came 0.820 and 0.991 s after completion. The published summaries already include the corrections, so the formal tables and graphs remain valid.

The [VM test log](../../results/supplemental/verification-tests.txt) records 30 passing tests with Ryu available, including the three simulated recovery tests. The two live failures above are separate checks.
