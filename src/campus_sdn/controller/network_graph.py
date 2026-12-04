# network_graph.py
"""
STEP 1 of the controller: the NETWORK MAP.

In a Software-Defined Network the controller must know the SHAPE of the network:
which switches exist and how they are wired together. We store that as a
"graph" = a map of points and the lines between them.

  - A switch is a NODE  (a point on the map)
  - A link   is an EDGE (a line connecting two switches)

This file has NO dependencies on Ryu or any other file, so we start here.
"""


class Link:
    """One cable connecting two switches."""
    def __init__(self, switch1, switch2, port_on_1, port_on_2):
        self.switch1 = switch1      # id of the first switch
        self.switch2 = switch2      # id of the second switch
        self.port_on_1 = port_on_1  # port number on switch1 facing switch2
        self.port_on_2 = port_on_2  # port number on switch2 facing switch1
        self.up = True              # is the cable working? True = working
        self.utilization = 0.0      # how busy the link is (0.0 empty, 1.0 full)


class Graph:
    """The whole network: switches + the links between them."""
    def __init__(self):
        self.switches = []      # list of switch ids, e.g. [1, 2, 3]
        self.links = []         # list of Link objects
        self.neighbors = {}     # switch_id -> list of switches it connects to
        self.util = {}          # (switchA, switchB) -> busy-ness of A->B

    # ---- add pieces of the network ---------------------------------------
    def add_switch(self, switch_id):
        if switch_id not in self.switches:
            self.switches.append(switch_id)
            self.neighbors[switch_id] = []

    def add_link(self, switch1, switch2, port_on_1, port_on_2):
        link = Link(switch1, switch2, port_on_1, port_on_2)
        self.links.append(link)
        self.neighbors[switch1].append(switch2)
        self.neighbors[switch2].append(switch1)
        # remember the link can be used in both directions
        self.util[(switch1, switch2)] = 0.0
        self.util[(switch2, switch1)] = 0.0

    # ---- change the state of a link --------------------------------------
    def set_link_down(self, switch1, switch2):
        """Mark the cable between two switches as broken."""
        for link in self.links:
            if (link.switch1 == switch1 and link.switch2 == switch2) or \
               (link.switch1 == switch2 and link.switch2 == switch1):
                link.up = False

    def set_utilization(self, switch1, switch2, value):
        """Record how busy the link is from switch1 towards switch2."""
        self.util[(switch1, switch2)] = value

    # ---- small helpers to look at the map --------------------------------
    def port_towards(self, switch1, switch2):
        """Which port on switch1 should we use to reach switch2?"""
        for link in self.links:
            if link.switch1 == switch1 and link.switch2 == switch2:
                return link.port_on_1
            if link.switch1 == switch2 and link.switch2 == switch1:
                return link.port_on_2
        return None

    def count_switches(self):
        return len(self.switches)

    def count_links(self):
        return len(self.links)
        