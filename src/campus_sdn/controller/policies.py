# policies.py
"""
STEP 3: LINK COST POLICIES.

Dijkstra finds the cheapest path.
These functions decide the cost of each link.

Uses only Python's built-in math module, not Ryu.
"""

import math


def hop_count_weight(graph, current, neighbor):
    """Every link has the same cost: 1."""
    return 1


def load_aware_weight(graph, current, neighbor):
    """
    Busy links get a higher cost.

    utilization:
        0.0 = empty
        0.5 = 50 percent busy
        1.0 = fully busy

    Formula:
        cost = exp(10 * utilization)
    """

    # Read utilization in this specific direction.
    # If no measurement exists, assume zero utilization.
    utilization = graph.util.get((current, neighbor), 0.0)

    # Keep utilization within the valid range: 0.0 to 1.0.
    utilization = max(0.0, min(utilization, 1.0))

    return math.exp(10 * utilization)


def weight_fn_for(policy_name):
    """Return the weight function for the selected policy."""
    if policy_name == "hop_count":
        return hop_count_weight

    if policy_name == "load_aware":
        return load_aware_weight

    raise ValueError("Unknown routing policy: " + str(policy_name))