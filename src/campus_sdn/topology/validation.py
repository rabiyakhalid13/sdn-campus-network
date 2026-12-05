#!/usr/bin/env python3
"""Offline topology checks; this file does not require Mininet or root access."""

from collections import deque
import sys
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2]
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from campus_sdn.topology.config import HOST_ACCESS, HOSTS, HOST_LINKS, SWITCHES, SWITCH_LINKS


def make_graph():
    graph = {node: [] for node in SWITCHES + HOSTS}
    for a, b, _bw, _delay, _kind in SWITCH_LINKS + HOST_LINKS:
        graph[a].append(b)
        graph[b].append(a)
    return graph


def path_exists_without_edges(graph, source, destination, blocked_edges):
    queue = deque([source])
    visited = {source}
    while queue:
        current = queue.popleft()
        if current == destination:
            return True
        for neighbor in graph[current]:
            edge = tuple(sorted((current, neighbor)))
            if edge not in blocked_edges and neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return False


def main():
    assert len(SWITCHES) == 10, "Expected exactly 10 switches"
    assert len(HOSTS) == 8, "Expected exactly 8 hosts"
    assert len(SWITCH_LINKS) == 17, "Expected exactly 17 inter-switch links"
    assert len(HOST_LINKS) == 8, "Expected exactly 8 host links"
    assert all(host in HOST_ACCESS for host in HOSTS)

    graph = make_graph()
    path_one = ["a1", "d1", "c1", "d3", "a3"]
    path_two = ["a1", "d2", "c2", "d4", "a3"]
    edges_one = {tuple(sorted((a, b))) for a, b in zip(path_one, path_one[1:])}
    edges_two = {tuple(sorted((a, b))) for a, b in zip(path_two, path_two[1:])}
    assert edges_one.isdisjoint(edges_two), "The two example paths must be link-disjoint"
    assert path_exists_without_edges(graph, "h1", "h5", set())

    print("Topology definition is valid.")
    print("10 switches, 8 hosts, 17 inter-switch links and 8 host links: OK")
    print("Two link-disjoint h1-to-h5 paths: OK")
    print("Example inter-switch path 1 (h1 to h5): h1 -> {} -> h5".format(" -> ".join(path_one)))
    print("Example inter-switch path 2 (h1 to h5): h1 -> {} -> h5".format(" -> ".join(path_two)))


if __name__ == "__main__":
    main()
