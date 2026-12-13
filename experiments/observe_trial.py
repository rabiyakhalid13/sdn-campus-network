"""Experiment-only timing hooks for the team's existing Ryu controller."""
import json
import os
import time
from pathlib import Path

from campus_sdn.controller.ryu_controller import CampusController
from campus_sdn.topology.config import DPIDS


NAMES = {int(value, 16): name for name, value in DPIDS.items()}


def record(**fields):
    path = Path(os.environ["SDN_RESULTS_DIR"]) / "events.jsonl"
    with path.open("a") as stream:
        print(json.dumps(fields), file=stream)


class ObservedCampus(CampusController):
    def handle_link_failure(self, switch1, switch2):
        detected = time.time()
        for link in self.graph.links:
            if link.up and {link.switch1, link.switch2} == {switch1, switch2}:
                record(event="down", timestamp=detected, link=[NAMES[switch1], NAMES[switch2]])
                break
        return super().handle_link_failure(switch1, switch2)

    def _finish_job(self, job_id, success):
        confirmed = time.time()
        job = self.pending.get(job_id)
        if success and job and not job["waiting"]:
            routes = {}
            for cookie in job["cookies"]:
                flow = self.flows.records[cookie]
                source = int(flow["source_mac"].split(":")[-1], 16)
                destination = int(flow["destination_mac"].split(":")[-1], 16)
                routes[f"h{source}-h{destination}"] = [NAMES[s] for s in flow["path"]]
            record(event="repair" if job["data"] is None else "install",
                   timestamp=confirmed, routes=routes)
        return super()._finish_job(job_id, success)
