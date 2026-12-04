# dijkstra.py
"""
STEP 2: FIND THE SHORTEST PATH.

Uses our Graph object, but does not depend on Ryu.

We implement our own min-heap instead of importing heapq.
"""


class MinHeap:
    """Keep the smallest (cost, switch_id) pair at the top."""

    def __init__(self):
        self.items = []

    def is_empty(self):
        return len(self.items) == 0

    def push(self, cost, switch_id):
        """Add an item, then move it upwards if necessary."""
        item = (cost, switch_id)
        self.items.append(item)

        index = len(self.items) - 1

        while index > 0:
            parent = (index - 1) // 2

            if self.items[parent] <= self.items[index]:
                break

            # Swap the child with its parent.
            self.items[parent], self.items[index] = (
                self.items[index],
                self.items[parent],
            )

            index = parent

    def pop(self):
        """Remove and return the smallest (cost, switch_id)."""
        if self.is_empty():
            raise IndexError("Cannot pop from an empty heap")

        smallest = self.items[0]
        last_item = self.items.pop()

        if not self.is_empty():
            self.items[0] = last_item
            index = 0

            while True:
                left = 2 * index + 1
                right = 2 * index + 2
                smallest_index = index

                if left < len(self.items):
                    if self.items[left] < self.items[smallest_index]:
                        smallest_index = left

                if right < len(self.items):
                    if self.items[right] < self.items[smallest_index]:
                        smallest_index = right

                if smallest_index == index:
                    break

                self.items[index], self.items[smallest_index] = (
                    self.items[smallest_index],
                    self.items[index],
                )

                index = smallest_index

        return smallest


def shortest_path(graph, source, destination, weight_fn=None):
    """
    Return a list of switch IDs forming the shortest path.

    Return [] if a switch is unknown or no working path exists.

    Without weight_fn, each link costs 1: hop-count routing.

    A custom weight function must accept:
        weight_fn(graph, current_switch, next_switch)

    It must return a finite, non-negative link cost.
    """
    if source not in graph.switches:
        return []

    if destination not in graph.switches:
        return []

    # Only working links may be used.
    # Store both directions because each cable connects two switches.
    active_edges = set()

    for link in graph.links:
        if link.up:
            active_edges.add((link.switch1, link.switch2))
            active_edges.add((link.switch2, link.switch1))

    # distance[switch] = cheapest cost found so far from source.
    distance = {}

    # previous[switch] = the switch used just before this one.
    previous = {}

    for switch in graph.switches:
        distance[switch] = float("inf")
        previous[switch] = None

    distance[source] = 0

    heap = MinHeap()
    heap.push(0, source)

    while not heap.is_empty():
        current_cost, current = heap.pop()

        # A cheaper entry may have been added after this old entry.
        if current_cost != distance[current]:
            continue

        # The cheapest route to the destination is now known.
        if current == destination:
            break

        # Sorting makes the processing order predictable.
        for neighbor in sorted(graph.neighbors[current]):
            if (current, neighbor) not in active_edges:
                continue

            if weight_fn is None:
                link_cost = 1
            else:
                link_cost = weight_fn(graph, current, neighbor)

            if not (0 <= link_cost < float("inf")):
                raise ValueError("Link cost must be finite and non-negative")

            new_cost = current_cost + link_cost

            if new_cost < distance[neighbor]:
                distance[neighbor] = new_cost
                previous[neighbor] = current
                heap.push(new_cost, neighbor)

    if distance[destination] == float("inf"):
        return []

    # Follow previous switches backwards:
    # destination -> ... -> source.
    path = []
    current = destination

    while current is not None:
        path.append(current)
        current = previous[current]

    # Turn it into source -> ... -> destination.
    path.reverse()

    return path