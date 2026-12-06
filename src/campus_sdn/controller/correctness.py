# correctness.py
"""
Small helpers for checking paths and topology.

No dependency on Ryu or other project modules.
"""


def no_loops_in_path(path):
    """
    Return True if no switch appears more than once.

    This checks repeated switches only.
    It does not check whether the links exist or are working.
    """
    seen = set()

    for switch in path:
        if switch in seen:
            return False

        seen.add(switch)

    return True


def graph_matches(graph, expected_switches, expected_links):
    """
    Check switch IDs and undirected link endpoints.

    expected_switches:
        Example: [1, 2, 3]

    expected_links:
        Example: [(1, 2), (2, 3)]

    Cable direction does not matter:
        (1, 2) is the same physical connection as (2, 1).

    Includes all recorded links, even links marked down.
    Does not check port numbers, utilization, or link health.

    Assumes at most one physical cable per switch pair.
    """

    # First, compare the switch IDs.
    if set(graph.switches) != set(expected_switches):
        return False

    # Convert actual links into direction-independent pairs.
    actual_links = set()

    for link in graph.links:
        endpoints = frozenset((link.switch1, link.switch2))
        actual_links.add(endpoints)

    # Convert expected links into the same format.
    wanted_links = set()

    for switch1, switch2 in expected_links:
        endpoints = frozenset((switch1, switch2))
        wanted_links.add(endpoints)

    return actual_links == wanted_links