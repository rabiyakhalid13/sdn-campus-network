# Rabiya — Live Controller Forwarding Verification

## Environment
- Ubuntu 20.04, Python 3.8.10
- Ryu 4.34
- Mininet 2.3.0 in .venv-mininet
- Policy: hop_count
- Controller port: 6655
- Repository: ~/sdn-campus-network

## Check 1: Actual forwarding path — PASS
Test traffic: h1 to h5 ICMP echo requests and replies.

Controller paths:
- h1 to h5: [7, 3, 1, 5, 9]
- h5 to h1: [9, 5, 1, 3, 7]

OVS rules were found in both directions on exactly:
a1, d1, c1, d3, a3.

Output ports matched the selected path.
Off-path switches had no priority-100 application rules.
Ping replies and rule counters confirmed forwarding.

Evidence:
- rabiya-live-forwarding/flows-active.txt
- rabiya-live-forwarding/controller.txt

## Check 2: Installed-traffic PacketIn observation — PASS
A 12-second passive observation on a1 during established traffic found:
- 11 PacketIns, all LLDP (0x88cc).
- 0 IPv4 PacketIns.

This conclusion applies only to the observed switch and time window.

Evidence:
- rabiya-live-forwarding/a1-openflow-observation.txt

## Check 3: Consistency after inactivity — PASS
The test ping finished naturally. Later inspection found:
- No priority-100 application rules on the ten campus switches.
- No routes installed in the controller dashboard.
- Switches and links remained up.

Active rules had idle_timeout=30 and send_flow_rem configured.
Exact expiry timing and individual FlowRemoved messages were not captured.

Evidence:
- rabiya-live-forwarding/flows-after-idle.txt
- rabiya-live-forwarding/dashboard-after-idle.txt

## Scope
One host pair was checked under hop-count routing.
These checks do not independently verify load-aware performance,
failure recovery timing, or link restoration.

