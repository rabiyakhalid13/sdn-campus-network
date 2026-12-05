#!/usr/bin/env python3
"""Three-tier 10-switch / 8-host campus network for Mininet.

Run from the repository root:
    sudo .venv/bin/python src/campus_sdn/topology/mininet_topology.py --controller-ip 127.0.0.1

The controller is developed separately by the controller-team member.
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from campus_sdn.topology.config import DPIDS, HOST_IPS, HOST_LINKS, HOSTS, SWITCHES, SWITCH_LINKS

try:
    from mininet.cli import CLI
    from mininet.link import TCLink
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.node import OVSSwitch, RemoteController
    from mininet.topo import Topo
except ImportError as exc:
    raise SystemExit(
        "Mininet is not installed for this Python interpreter. Install Mininet and "
        "Open vSwitch in the Ubuntu VM, then run this script with sudo."
    ) from exc


class CampusTopology(Topo):
    """A redundant three-tier campus topology with static host IP addresses."""

    def build(self):
        for switch in SWITCHES:
            self.addSwitch(
                switch,
                dpid=DPIDS[switch],
                protocols="OpenFlow13",
                failMode="secure",
            )

        for host in HOSTS:
            self.addHost(host, ip=HOST_IPS[host])

        for host, switch, bandwidth, delay, _link_type in HOST_LINKS:
            self.addLink(
                host, switch, cls=TCLink, bw=bandwidth,
                delay="{}ms".format(delay),
            )

        for switch_a, switch_b, bandwidth, delay, _link_type in SWITCH_LINKS:
            self.addLink(
                switch_a, switch_b, cls=TCLink, bw=bandwidth,
                delay="{}ms".format(delay),
            )


def create_network(controller_ip="127.0.0.1", controller_port=6653):
    """Create and start the Mininet network with a remote OpenFlow 1.3 controller."""
    topology = CampusTopology()
    network = Mininet(
        topo=topology,
        controller=None,
        switch=OVSSwitch,
        link=TCLink,
        autoSetMacs=True,
        build=False,
    )
    network.addController(
        "c0", controller=RemoteController,
        ip=controller_ip, port=int(controller_port),
    )
    network.build()
    network.start()

    # Static ARP avoids broadcast ARP flooding in this looped topology.
    network.staticArp()
    return network


def main():
    parser = argparse.ArgumentParser(description="Run the SDN campus topology in Mininet.")
    parser.add_argument("--controller-ip", default="127.0.0.1")
    parser.add_argument("--controller-port", type=int, default=6653)
    args = parser.parse_args()

    setLogLevel("info")
    network = None
    try:
        network = create_network(args.controller_ip, args.controller_port)
        print("\nCampus network started.")
        print("Switches: {} | Hosts: {} | Inter-switch links: {}".format(
            len(SWITCHES), len(HOSTS), len(SWITCH_LINKS)
        ))
        print("Run 'pingall' in the Mininet CLI; expected packet loss is 0%.")
        print("Run 'links' to inspect switch connections, or 'exit' to stop.\n")
        CLI(network)
    finally:
        if network is not None:
            network.stop()


if __name__ == "__main__":
    main()
