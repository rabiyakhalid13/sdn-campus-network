"""Shared topology values used by the Mininet script and offline checks."""

SWITCHES = [
    "c1", "c2",
    "d1", "d2", "d3", "d4",
    "a1", "a2", "a3", "a4",
]

HOSTS = ["h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8"]

# Each host belongs to one access switch (two hosts per access switch).
HOST_ACCESS = {
    "h1": "a1", "h2": "a1",
    "h3": "a2", "h4": "a2",
    "h5": "a3", "h6": "a3",
    "h7": "a4", "h8": "a4",
}

# Each tuple is: (switch_a, switch_b, bandwidth_Mbps, delay_ms, link_type).
# 1 core-core + 8 distribution-core + 8 access-distribution = 17 links.
SWITCH_LINKS = [
    ("c1", "c2", 40, 2, "core-core"),
    ("d1", "c1", 20, 2, "distribution-core"),
    ("d1", "c2", 20, 2, "distribution-core"),
    ("d2", "c1", 20, 2, "distribution-core"),
    ("d2", "c2", 20, 2, "distribution-core"),
    ("d3", "c1", 20, 2, "distribution-core"),
    ("d3", "c2", 20, 2, "distribution-core"),
    ("d4", "c1", 20, 2, "distribution-core"),
    ("d4", "c2", 20, 2, "distribution-core"),
    ("a1", "d1", 10, 1, "access-distribution"),
    ("a1", "d2", 10, 1, "access-distribution"),
    ("a2", "d1", 10, 1, "access-distribution"),
    ("a2", "d2", 10, 1, "access-distribution"),
    ("a3", "d3", 10, 1, "access-distribution"),
    ("a3", "d4", 10, 1, "access-distribution"),
    ("a4", "d3", 10, 1, "access-distribution"),
    ("a4", "d4", 10, 1, "access-distribution"),
]

HOST_LINKS = [
    (host, access, 10, 1, "host-access")
    for host, access in HOST_ACCESS.items()
]

# Stable datapath IDs make controller logs and flow inspection easier to read.
DPIDS = {
    "c1": "0000000000000001",
    "c2": "0000000000000002",
    "d1": "0000000000000003",
    "d2": "0000000000000004",
    "d3": "0000000000000005",
    "d4": "0000000000000006",
    "a1": "0000000000000007",
    "a2": "0000000000000008",
    "a3": "0000000000000009",
    "a4": "000000000000000a",
}

HOST_IPS = {host: "10.0.0.{}/24".format(index) for index, host in enumerate(HOSTS, start=1)}

# Default candidate failure links. Check the active path in the controller view
# before each S3 trial and change these values if the selected path is different.
DEFAULT_ACCESS_FAILURE = ("a1", "d1")
DEFAULT_DISTRIBUTION_FAILURE = ("d1", "c1")
DEFAULT_S4_FAILURE = ("a1", "d1")
