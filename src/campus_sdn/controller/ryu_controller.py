"""Campus controller: OpenFlow 1.3, topology discovery and reactive IPv4 routes.

Requires the six learning modules and Hassan's topology/config.py.
See docs/RABIYA_CONTROLLER_INTERFACES.md for the integrated interfaces.
"""

import os
import json
import time
from collections import Counter

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import (
    CONFIG_DISPATCHER, MAIN_DISPATCHER, DEAD_DISPATCHER, set_ev_cls,
)
from ryu.lib import hub
from ryu.lib.packet import packet, ethernet
from ryu.ofproto import ofproto_v1_3
from ryu.topology import event
from ryu.topology.api import get_switch

from campus_sdn.controller.network_graph import Graph
from campus_sdn.controller.dijkstra import shortest_path
from campus_sdn.controller.policies import weight_fn_for
from campus_sdn.controller.host_tracker import HostTracker
from campus_sdn.controller.packet_filter import should_ignore
from campus_sdn.controller.correctness import graph_matches
from campus_sdn.controller.flow_manager import FlowManager
from campus_sdn.monitoring.statistics_monitor import StatisticsMonitor
from campus_sdn.monitoring.dashboard import TerminalDashboard
from campus_sdn.monitoring.csv_logger import CSVLogger
from campus_sdn.topology.config import DPIDS, SWITCHES, SWITCH_LINKS, HOST_LINKS


class CampusController(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(CampusController, self).__init__(*args, **kwargs)
        self.graph = Graph()
        self.hosts = HostTracker()
        self.datapaths = {}
        self.port_inventory = {}
        self.down_ports = set()
        self.flows = FlowManager(self.graph, self.datapaths)


        self.stats_monitor = StatisticsMonitor()

        experiment_policy = os.environ.get("SDN_POLICY")
        if experiment_policy is None:
            self.policy_name = os.environ.get("CAMPUS_ROUTING_POLICY", "hop_count")
        else:
            policy_names = {"hop": "hop_count", "load": "load_aware"}
            if experiment_policy.lower() not in policy_names:
                raise ValueError("SDN_POLICY must be 'hop' or 'load'")
            self.policy_name = policy_names[experiment_policy.lower()]
        self.weight_fn = weight_fn_for(self.policy_name)

        stats_path = os.environ.get("SDN_STATS_CSV") or os.environ.get(
            "CAMPUS_UTILIZATION_CSV", "results/link_utilization.csv"
        )
        self.csv_logger = CSVLogger(stats_path)

        # Mininet DPID strings are hexadecimal; Ryu datapath IDs are integers.
        self.expected_switches = [int(DPIDS[name], 16) for name in SWITCHES]
        self.expected_links = [
            (int(DPIDS[a], 16), int(DPIDS[b], 16))
            for a, b, _bw, _delay, _kind in SWITCH_LINKS
        ]
        self.host_counts = Counter(
            int(DPIDS[switch], 16)
            for _host, switch, _bw, _delay, _kind in HOST_LINKS
        )
        self.discovery_complete = False

        # A pending job holds the first packet until all installation barriers
        # have replied. Later packets of that pair may be retransmitted.
        self.pending = {}
        self.barriers = {}
        self.next_job = 0
        self.dashboard = TerminalDashboard()
        self.dashboard_enabled = os.environ.get("CAMPUS_DASHBOARD") == "1"
        self.maintenance_thread = hub.spawn(self._maintenance)

        self.stats_thread = hub.spawn(
            self.stats_monitor.poll_statistics,
            self.datapaths,
            1
        )

        self.logger.info("Routing policy: %s", self.policy_name)

    # ---------- switch setup and topology ----------

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features(self, ev):
        dp = ev.msg.datapath
        if dp.id not in self.expected_switches:
            self.logger.warning("Ignoring unexpected DPID %s", dp.id)
            return
        self.datapaths[dp.id] = dp
        self.graph.add_switch(dp.id)
        parser, ofp = dp.ofproto_parser, dp.ofproto

        # Remove only this controller's old path rules, not unrelated rules.
        dp.send_msg(parser.OFPFlowMod(
            datapath=dp,
            cookie=FlowManager.COOKIE_PREFIX,
            cookie_mask=FlowManager.COOKIE_PREFIX_MASK,
            table_id=ofp.OFPTT_ALL,
            command=ofp.OFPFC_DELETE,
            out_port=ofp.OFPP_ANY,
            out_group=ofp.OFPG_ANY,
            match=parser.OFPMatch(),
        ))
        # Unknown packets are sent in full to this controller.
        actions = [parser.OFPActionOutput(ofp.OFPP_CONTROLLER, ofp.OFPCML_NO_BUFFER)]
        dp.send_msg(parser.OFPFlowMod(
            datapath=dp,
            table_id=0,
            priority=0,
            match=parser.OFPMatch(),
            instructions=[parser.OFPInstructionActions(
                ofp.OFPIT_APPLY_ACTIONS, actions
            )],
        ))

    def _refresh_ports(self):
        for switch in get_switch(self, None):
            if switch.dp.id in self.expected_switches:
                # Topology Port objects expose is_down(); they are NOT raw
                # OpenFlow OFPPort descriptions with public state/config fields.
                self.port_inventory[switch.dp.id] = {
                    port.port_no: port.is_down() for port in switch.ports
                }

    @set_ev_cls(event.EventSwitchEnter)
    def switch_enter(self, ev):
        self._refresh_ports()

    @set_ev_cls(event.EventLinkAdd)
    def link_add(self, ev):
        a, b = ev.link.src, ev.link.dst
        if frozenset((a.dpid, b.dpid)) not in {
            frozenset(edge) for edge in self.expected_links
        }:
            self.logger.warning("Ignoring unexpected link %s-%s", a.dpid, b.dpid)
            return
        self.graph.add_switch(a.dpid)
        self.graph.add_switch(b.dpid)

        # Ryu reports both directions. Update an existing cable rather than
        # appending duplicate links, and restore its up flag on rediscovery.
        existing = None
        for link in self.graph.links:
            if {link.switch1, link.switch2} == {a.dpid, b.dpid}:
                existing = link
                break
        was_down = existing is not None and not existing.up
        if existing is None:
            self.graph.add_link(a.dpid, b.dpid, a.port_no, b.port_no)
            existing = self.graph.links[-1]
        elif existing.switch1 == a.dpid:
            existing.port_on_1, existing.port_on_2 = a.port_no, b.port_no
        else:
            existing.port_on_1, existing.port_on_2 = b.port_no, a.port_no
        existing.up = (
            (a.dpid, a.port_no) not in self.down_ports
            and (b.dpid, b.port_no) not in self.down_ports
        )
        if was_down and existing.up:
            self.dashboard.link_event(a.dpid, b.dpid, "restored")
        self._refresh_ports()
        if not self.discovery_complete:
            if (graph_matches(self.graph, self.expected_switches, self.expected_links)
                    and all(link.up for link in self.graph.links)
                    and all(s in self.datapaths for s in self.expected_switches)):
                self.discovery_complete = True
                self.logger.info("Initial topology ready: 10 switches, 17 links")

    @set_ev_cls(event.EventLinkDelete)
    def link_delete(self, ev):
        self.handle_link_failure(ev.link.src.dpid, ev.link.dst.dpid, "LinkDelete")

    @set_ev_cls(ofp_event.EventOFPPortStatus, MAIN_DISPATCHER)
    def port_status(self, ev):
        msg = ev.msg
        dp, port = msg.datapath, msg.desc
        key = (dp.id, port.port_no)
        down = (
            msg.reason == dp.ofproto.OFPPR_DELETE
            or bool(port.state & dp.ofproto.OFPPS_LINK_DOWN)
            or bool(port.config & dp.ofproto.OFPPC_PORT_DOWN)
        )
        self.port_inventory.setdefault(dp.id, {})[port.port_no] = down
        if down:
            self.down_ports.add(key)
            for link in self.graph.links:
                if ((link.switch1 == dp.id and link.port_on_1 == port.port_no)
                        or (link.switch2 == dp.id and link.port_on_2 == port.port_no)):
                    self.handle_link_failure(link.switch1, link.switch2, "PortStatus")
            for mac, location in list(self.hosts.hosts.items()):
                if location == key:
                    self.flows.invalidate_host(mac)
                    self.hosts.remove(mac)
        else:
            self.down_ports.discard(key)
            # Do not assume the cable is working yet. LLDP LinkAdd confirms it.

    @set_ev_cls(ofp_event.EventOFPStateChange, [MAIN_DISPATCHER, DEAD_DISPATCHER])
    def switch_state(self, ev):
        dp = ev.datapath
        if ev.state == MAIN_DISPATCHER and dp.id in self.expected_switches:
            self.datapaths[dp.id] = dp
            self.stats_monitor.reset_switch(dp.id)
        elif ev.state == DEAD_DISPATCHER and self.datapaths.get(dp.id) is dp:
            del self.datapaths[dp.id]
            self.dashboard.event(f"Switch {self.dashboard.names[dp.id]} disconnected")
            self.flows.invalidate_switch(dp.id)
            self._cancel_jobs_for_switch(dp.id)
            for link in self.graph.links:
                if link.up and dp.id in (link.switch1, link.switch2):
                    self.dashboard.link_event(link.switch1, link.switch2, "down")
                    link.up = False
            for mac, location in list(self.hosts.hosts.items()):
                if location[0] == dp.id:
                    self.hosts.remove(mac)

    # ---------- Dinnar's public integration hooks ----------

    def build_port_mappings(self):

        port_capacities = {}
        port_to_neighbor = {}
        port_to_peer = {}

        # Obtain link capacities from Hassan's configuration
        link_capacities = {}

        for a, b, bw, delay, kind in SWITCH_LINKS:

            switch1 = int(DPIDS[a], 16)
            switch2 = int(DPIDS[b], 16)

            link_capacities[(switch1, switch2)] = bw
            link_capacities[(switch2, switch1)] = bw

        # Obtain actual port numbers from the discovered graph
        for link in self.graph.links:

            if not link.up:
                continue

            s1 = link.switch1
            s2 = link.switch2

            p1 = link.port_on_1
            p2 = link.port_on_2

            capacity = link_capacities.get((s1, s2))

            if capacity is None:
                continue

            # Direction: switch1 to switch2
            port_capacities[(s1, p1)] = capacity
            port_to_neighbor[(s1, p1)] = s2
            port_to_peer[(s1, p1)] = (s2, p2)

            # Direction: switch2 to switch1
            port_capacities[(s2, p2)] = capacity
            port_to_neighbor[(s2, p2)] = s1
            port_to_peer[(s2, p2)] = (s1, p1)

        return port_capacities, port_to_neighbor, port_to_peer
    
    
    @set_ev_cls(ofp_event.EventOFPPortStatsReply, MAIN_DISPATCHER)
    def port_stats_reply(self, ev):

        msg = ev.msg
        switch_id = msg.datapath.id

        if self.datapaths.get(switch_id) is not msg.datapath:
            return

        port_capacities, port_to_neighbor, port_to_peer = (
            self.build_port_mappings()
        )

        results = self.stats_monitor.process_port_stats_reply(
            msg,
            port_capacities
        )

        timestamp = time.time()

        for key, utilization in results.items():

            src_switch, src_port = key

            if key not in port_to_peer:
                continue

            dst_switch, dst_port = port_to_peer[key]

            self.set_utilization(
                src_switch,
                dst_switch,
                utilization
            )

            self.csv_logger.log_utilization(
                timestamp,
                src_switch,
                src_port,
                dst_switch,
                dst_port,
                utilization
            )



    def set_utilization(self, switch1, switch2, value):
        """Update ONE direction with utilization as a fraction, not percent."""
        value = float(value)
        if not (0.0 <= value <= 1.0):
            raise ValueError("Utilization must be a finite fraction from 0 to 1")
        if (switch1, switch2) not in self.graph.util:
            raise ValueError("Unknown directed link")
        self.graph.set_utilization(switch1, switch2, value)
        self.dashboard.sample_times[(switch1, switch2)] = time.monotonic()

    def lookup_flows_on_link(self, switch1, switch2):
        return self.flows.lookup_flows_on_link(switch1, switch2)

    def request_reroute(self):
        """Optional batch hook after new statistics warrant route changes.

        This invalidates routes; next packets recalculate them. Dinnar should
        apply thresholds/hysteresis before calling, not call per port sample.
        Updating utilization alone does not move already installed flows.
        """
        for job_id in list(self.pending):
            self._finish_job(job_id, False)
        for cookie in list(self.flows.records):
            self.flows.delete_record(cookie)

    def _recovery_event(self, context, event, **details):
        """Machine-readable timing in controller.log; independent of the dashboard.

        The interval starts at controller notification, not at physical failure.
        A barrier confirms switch processing, not end-to-end packet delivery.
        """
        now = time.monotonic()
        record = {key: value for key, value in context.items() if key != "started"}
        record.update(event=event, epoch=time.time(),
                      elapsed_ms=(now - context["started"]) * 1000.0, **details)
        self.logger.info("RECOVERY_EVENT %s", json.dumps(record, sort_keys=True))

    def handle_link_failure(self, switch1, switch2, event_source="direct"):
        """Replace affected routes and timestamp the first cable-down notification."""
        started, detected_epoch = time.monotonic(), time.time()
        cable = next((link for link in self.graph.links
                      if {link.switch1, link.switch2} == {switch1, switch2}), None)
        # PortStatus at both ends and LinkDelete can describe the same outage.
        # Only a transition from up to down opens a new timing record.
        if cable is None or not cable.up:
            return []
        context = {
            "recovery_id": "%s-%s-%s" % (min(switch1, switch2),
                                         max(switch1, switch2), time.monotonic_ns()),
            "link": sorted((switch1, switch2)), "source": event_source,
            "detected_epoch": detected_epoch, "started": started,
        }
        affected = self.lookup_flows_on_link(switch1, switch2)
        self._recovery_event(context, "detected", affected_directions=len(affected))

        for link in self.graph.links:

            if {link.switch1, link.switch2} == {switch1, switch2}:

                if link.up:
                    self.dashboard.link_event(switch1, switch2, "down")
                link.up = False
                self.stats_monitor.reset_port(
                    link.switch1,
                    link.port_on_1
                )

                self.stats_monitor.reset_port(
                    link.switch2,
                    link.port_on_2
                )

        pairs = set()
        for record in affected:
            pairs.add(tuple(sorted((record["source_mac"], record["destination_mac"]))))
            self.flows.delete_record(record["cookie"])
        self._cancel_invalid_jobs()
        for source_mac, destination_mac in sorted(pairs):
            self._install_host_pair(source_mac, destination_mac, recovery_context=context)
        if not pairs:
            self._recovery_event(context, "unaffected", affected_pairs=0)
        if pairs:
            self.logger.info("Link %s-%s down: %s host pairs affected",
                             switch1, switch2, len(pairs))
        return affected

    # ---------- host learning and forwarding ----------

    def _host_ports(self, switch):
        """Physical access-switch ports minus ALL known inter-switch ports.

        Down cables remain in the inventory so a failed trunk never turns
        into a host-facing port. No Mininet port numbers are hard-coded.
        """
        dp = self.datapaths.get(switch)
        if dp is None or switch not in self.host_counts:
            return set()
        trunks = set()
        for link in self.graph.links:
            if link.switch1 == switch:
                trunks.add(link.port_on_1)
            if link.switch2 == switch:
                trunks.add(link.port_on_2)
        candidates = {
            number for number in self.port_inventory.get(switch, {})
            if 0 < number < dp.ofproto.OFPP_MAX and number not in trunks
        }
        # Unexpected extra interfaces mean we cannot safely classify ports.
        if len(candidates) != self.host_counts[switch]:
            return set()
        return {
            number for number in candidates
            if (switch, number) not in self.down_ports
            and not self.port_inventory[switch][number]
        }

    def _packet_out(self, dp, ports, data):
        if ports:
            dp.send_msg(dp.ofproto_parser.OFPPacketOut(
                datapath=dp,
                buffer_id=dp.ofproto.OFP_NO_BUFFER,
                in_port=dp.ofproto.OFPP_CONTROLLER,
                actions=[dp.ofproto_parser.OFPActionOutput(p) for p in sorted(ports)],
                data=data,
            ))

    def _edge_delivery(self, data, ingress_switch, ingress_port):
        """Controller copies directly to edge ports; NEVER OFPP_FLOOD.

        This bootstraps unknown destinations even with Mininet static ARP.
        Copies do not traverse inter-switch links, so they cannot loop there.
        """
        for switch, dp in list(self.datapaths.items()):
            ports = self._host_ports(switch)
            if switch == ingress_switch:
                ports.discard(ingress_port)
            self._packet_out(dp, ports, data)

    def _release_packet(self, job):
        dp = self.datapaths.get(job["ingress_switch"])
        path = job["forward"]
        if dp is None or dp.id not in path:
            return
        index = path.index(dp.id)
        if index == len(path) - 1:
            out_port = job["destination_port"]
        else:
            out_port = self.graph.port_towards(dp.id, path[index + 1])
        if out_port is not None:
            self._packet_out(dp, {out_port}, job["data"])

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in(self, ev):
        msg = ev.msg
        dp = msg.datapath
        if dp.id not in self.datapaths or not self.discovery_complete:
            return
        eth = packet.Packet(msg.data).get_protocol(ethernet.ethernet)
        if eth is None or should_ignore(eth.ethertype):
            return
        # This project handles ordinary untagged IPv4 and ARP, not VLANs.
        if eth.ethertype not in (0x0800, 0x0806):
            return
        if int(eth.src.split(":")[0], 16) & 1:
            return  # Never learn a multicast/broadcast source address.
        ingress = msg.match["in_port"]
        if ingress in self._host_ports(dp.id):
            old = self.hosts.get_location(eth.src)
            changed = self.hosts.learn(eth.src, dp.id, ingress)
            if changed and old is not None:
                self.flows.invalidate_host(eth.src)
                self._cancel_invalid_jobs()
        destination = self.hosts.get_location(eth.dst)

        # ARP and unknown destinations use bounded controller edge delivery.
        if eth.ethertype == 0x0806 or destination is None:
            if ingress in self._host_ports(dp.id):
                self._edge_delivery(msg.data, dp.id, ingress)
            return
        self._install_host_pair(eth.src, eth.dst, dp.id, msg.data)

    def _install_host_pair(self, source_mac, destination_mac, ingress_switch=None, data=None,
                           recovery_context=None):
        source = self.hosts.get_location(source_mac)
        destination = self.hosts.get_location(destination_mac)
        if source is None or destination is None:
            return
        if source[1] not in self._host_ports(source[0]):
            return
        if destination[1] not in self._host_ports(destination[0]):
            return
        pair = tuple(sorted((source_mac, destination_mac)))
        if any(job["pair"] == pair for job in self.pending.values()):
            return

        forward = shortest_path(self.graph, source[0], destination[0], self.weight_fn)
        reverse = shortest_path(self.graph, destination[0], source[0], self.weight_fn)
        if not forward or not reverse:
            if data is None:
                self.dashboard.event(f"No backup route for {source_mac} / {destination_mac}")
            self.logger.warning("No bidirectional path for %s -> %s", source_mac, destination_mac)
            if recovery_context is not None:
                self._recovery_event(recovery_context, "no_route",
                                     pair=[source_mac, destination_mac])
            return
        try:
            cookies = self.flows.install_bidirectional(
                forward, reverse, source_mac, destination_mac, source[1], destination[1]
            )
        except (ValueError, KeyError) as exc:
            if data is None:
                self.dashboard.event(f"Recovery install failed for {source_mac} / {destination_mac}")
            self.logger.warning("Cannot install path: %s", exc)
            if recovery_context is not None:
                self._recovery_event(recovery_context, "install_failed",
                                     pair=[source_mac, destination_mac], error=str(exc))
            return

        # A barrier on every affected connection confirms preceding messages
        # were processed there. Error events and timeouts cancel the job.
        self.next_job += 1
        job_id = self.next_job
        switches = set(forward + reverse)
        job = {
            "pair": pair, "cookies": cookies, "switches": switches,
            "recovery_context": recovery_context,
            "waiting": set(), "deadline": time.monotonic() + 5,
            "forward": forward, "destination_port": destination[1],
            "ingress_switch": ingress_switch, "data": bytes(data) if data is not None else None,
        }
        self.pending[job_id] = job
        requests = []
        for switch in sorted(switches):
            target = self.datapaths[switch]
            request = target.ofproto_parser.OFPBarrierRequest(target)
            target.set_xid(request)
            key = (switch, request.xid)
            job["waiting"].add(key)
            self.barriers[key] = job_id
            requests.append((target, request))
        # Register ALL waits before sending; send_msg can yield to other tasks.
        for target, request in requests:
            target.send_msg(request)
        self.logger.info("Paths %s -> %s: forward=%s reverse=%s",
                         source_mac, destination_mac, forward, reverse)

    # ---------- installation completion and flow records ----------

    def _finish_job(self, job_id, success):
        job = self.pending.pop(job_id, None)
        if job is None:
            return
        for key in job["waiting"]:
            self.barriers.pop(key, None)
        if job.get("recovery_context") is not None:
            self._recovery_event(job["recovery_context"],
                                 "confirmed" if success else "cancelled",
                                 pair=list(job["pair"]))
        if job["data"] is None:
            outcome = "confirmed" if success else "cancelled"
            self.dashboard.event(f"Recovery {outcome} for {' / '.join(job['pair'])}")
        if success:
            if job["data"] is not None:
                self._release_packet(job)
        else:
            for cookie in job["cookies"]:
                self.flows.delete_record(cookie)

    def _cancel_invalid_jobs(self):
        for job_id, job in list(self.pending.items()):
            if any(cookie not in self.flows.records for cookie in job["cookies"]):
                self._finish_job(job_id, False)

    def _cancel_jobs_for_switch(self, switch):
        for job_id, job in list(self.pending.items()):
            if switch in job["switches"]:
                self._finish_job(job_id, False)

    @set_ev_cls(ofp_event.EventOFPBarrierReply, MAIN_DISPATCHER)
    def barrier_reply(self, ev):
        key = (ev.msg.datapath.id, ev.msg.xid)
        job_id = self.barriers.pop(key, None)
        job = self.pending.get(job_id)
        if job is not None:
            job["waiting"].discard(key)
            if not job["waiting"]:
                self._finish_job(job_id, True)

    @set_ev_cls(ofp_event.EventOFPFlowRemoved, MAIN_DISPATCHER)
    def flow_removed(self, ev):
        self.flows.handle_flow_removed(ev.msg.datapath.id, ev.msg.cookie)
        self._cancel_invalid_jobs()

    @set_ev_cls(ofp_event.EventOFPErrorMsg, [CONFIG_DISPATCHER, MAIN_DISPATCHER])
    def openflow_error(self, ev):
        self.logger.error("OpenFlow error: switch=%s type=%s code=%s xid=%s",
                          ev.msg.datapath.id, ev.msg.type, ev.msg.code, ev.msg.xid)
        self._cancel_jobs_for_switch(ev.msg.datapath.id)

    def _maintenance(self):
        next_dashboard = 0
        while True:
            now = time.monotonic()
            for job_id, job in list(self.pending.items()):
                if now > job["deadline"]:
                    self.logger.warning("Installation barrier timeout")
                    self._finish_job(job_id, False)
            if self.dashboard_enabled and now >= next_dashboard:
                self.logger.info("\n%s", self.dashboard.render(self))
                next_dashboard = now + 2
            hub.sleep(1)
