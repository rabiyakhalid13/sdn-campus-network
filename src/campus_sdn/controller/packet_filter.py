# packet_filter.py
"""
Ignore selected packet types in normal host forwarding.

This file does not parse packets.
The Ryu controller will extract the EtherType and pass it here.
"""

# Standard Ethernet protocol identifiers.
ETH_TYPE_LLDP = 0x88CC
ETH_TYPE_IPV6 = 0x86DD


def should_ignore(ethertype):
    """
    Return True for LLDP and IPv6.
    Return False for other EtherTypes.
    """
    return ethertype in (ETH_TYPE_LLDP, ETH_TYPE_IPV6)