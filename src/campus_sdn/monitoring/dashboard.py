"""Read-only terminal snapshots of the campus controller."""
import time
from collections import deque

from campus_sdn.topology.config import DPIDS


class TerminalDashboard:
    def __init__(self):
        self.names = {int(dpid, 16): name for name, dpid in DPIDS.items()}
        self.events = deque(maxlen=10)
        self.sample_times = {}

    def event(self, message):
        self.events.append(f"{time.strftime('%H:%M:%S')}  {message}")

    def link_event(self, a, b, state):
        self.event(f"Link {self.names[a]} -- {self.names[b]} {state}")
        self.sample_times.pop((a, b), None)
        self.sample_times.pop((b, a), None)

    def render(self, controller):
        c = controller
        now = time.monotonic()
        lines = [f"Campus SDN | {time.strftime('%H:%M:%S')} | policy {c.policy_name}"]
        lines.append("Switches  " + "  ".join(
            f"{name}={'up' if switch in c.datapaths else 'offline'}"
            for switch, name in self.names.items()
        ))
        lines.append("Links (switch:port)       State     TX forward / reverse")
        links = {frozenset((link.switch1, link.switch2)): link for link in c.graph.links}
        for a, b in c.expected_links:
            link = links.get(frozenset((a, b)))
            if link is None:
                lines.append(f"{self.names[a]} -- {self.names[b]}  awaiting discovery")
                continue
            endpoints = (f"{self.names[a]}:{c.graph.port_towards(a, b)} -- "
                         f"{self.names[b]}:{c.graph.port_towards(b, a)}")
            utilization = []
            for edge in ((a, b), (b, a)):
                sampled = self.sample_times.get(edge)
                if not link.up or sampled is None:
                    utilization.append("--")
                elif now - sampled > 5:
                    utilization.append("stale")
                else:
                    utilization.append(f"{c.graph.util[edge]:.1%}")
            state = "up" if link.up else "down"
            lines.append(f"{endpoints:<25} {state:<9} {' / '.join(utilization)}")
        lines.append("IPv4 routes")
        pending = {cookie for job in c.pending.values() for cookie in job["cookies"]}
        for cookie, record in sorted(c.flows.records.items()):
            path = " -> ".join(self.names[s] for s in record["path"])
            state = "pending" if cookie in pending else "active"
            lines.append(f"{state:<8} {record['source_mac']} -> {record['destination_mac']}  {path}")
        if not c.flows.records:
            lines.append("No routes installed")
        lines.append("Recent events")
        lines.extend(self.events or ["No events yet"])
        return "\n".join(lines)
