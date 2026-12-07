"""Install and track IPv4 unicast paths. No direct Ryu import is needed.

OpenFlow messages are created through each connected Ryu datapath.
The controller waits for barriers before releasing the first packet.
"""


class FlowManager:
    COOKIE_PREFIX = 0xCA00000000000000
    COOKIE_PREFIX_MASK = 0xFF00000000000000

    def __init__(self, graph, datapaths, idle_timeout=30):
        self.graph = graph
        self.datapaths = datapaths
        self.idle_timeout = idle_timeout
        self.records = {}
        self.next_cookie = self.COOKIE_PREFIX

    def _plan(self, path, destination_port):
        """Validate first, before sending any rules. Return (switch, out_port)."""
        if not path or len(path) != len(set(path)):
            raise ValueError("Path must be non-empty and loop-free")
        plan = []
        for index, switch in enumerate(path):
            if switch not in self.datapaths:
                raise ValueError("A path switch is disconnected")
            if index == len(path) - 1:
                out_port = destination_port
            else:
                neighbor = path[index + 1]
                working = any(
                    link.up and {link.switch1, link.switch2} == {switch, neighbor}
                    for link in self.graph.links
                )
                if not working:
                    raise ValueError("Path contains a missing or down link")
                out_port = self.graph.port_towards(switch, neighbor)
            if not isinstance(out_port, int) or out_port <= 0:
                raise ValueError("Invalid output port")
            plan.append((switch, out_port))
        return plan

    def _install_direction(self, path, plan, source_mac, destination_mac):
        self.next_cookie += 1
        cookie = self.next_cookie
        self.records[cookie] = {
            "cookie": cookie,
            "source_mac": source_mac,
            "destination_mac": destination_mac,
            "path": tuple(path),
            "remaining_switches": set(path),
        }
        # Send the destination rule first, then work back towards the source.
        for switch, out_port in reversed(plan):
            dp = self.datapaths[switch]
            parser = dp.ofproto_parser
            ofp = dp.ofproto
            actions = [parser.OFPActionOutput(out_port)]
            instruction = parser.OFPInstructionActions(
                ofp.OFPIT_APPLY_ACTIONS, actions
            )
            rule = parser.OFPFlowMod(
                datapath=dp,
                cookie=cookie,
                table_id=0,
                command=ofp.OFPFC_ADD,
                idle_timeout=self.idle_timeout,
                hard_timeout=0,
                priority=100,
                flags=ofp.OFPFF_SEND_FLOW_REM,
                match=parser.OFPMatch(
                    eth_type=0x0800,
                    eth_src=source_mac,
                    eth_dst=destination_mac,
                ),
                instructions=[instruction],
            )
            dp.send_msg(rule)
        return cookie

    def install_bidirectional(self, forward, reverse, source_mac,
                              destination_mac, source_port, destination_port):
        """Install separately calculated forward/reverse paths; return cookies.

        A cookie identifies ONE directional path, not one switch rule.
        Sending rules is not proof of installation: the caller must use
        OpenFlow barriers and handle errors/disconnects.
        """
        if not forward or not reverse:
            raise ValueError("Both directions need a path")
        if forward[0] != reverse[-1] or forward[-1] != reverse[0]:
            raise ValueError("Forward/reverse endpoints do not match")
        forward_plan = self._plan(forward, destination_port)
        reverse_plan = self._plan(reverse, source_port)
        source_mac = source_mac.lower()
        destination_mac = destination_mac.lower()

        # Replace any old rules for this host pair.
        for cookie, record in list(self.records.items()):
            if {record["source_mac"], record["destination_mac"]} == {
                source_mac, destination_mac
            }:
                self.delete_record(cookie)

        cookies = []
        try:
            cookies.append(self._install_direction(
                forward, forward_plan, source_mac, destination_mac
            ))
            cookies.append(self._install_direction(
                reverse, reverse_plan, destination_mac, source_mac
            ))
        except Exception:
            # Also remove any partially installed direction.
            for cookie, record in list(self.records.items()):
                if {record["source_mac"], record["destination_mac"]} == {
                    source_mac, destination_mac
                }:
                    self.delete_record(cookie)
            raise
        return cookies

    def lookup_flows_on_link(self, switch1, switch2):
        """Return record snapshots using this physical link, either direction."""
        result = []
        for record in self.records.values():
            edges = zip(record["path"], record["path"][1:])
            if any({a, b} == {switch1, switch2} for a, b in edges):
                snapshot = dict(record)
                snapshot["remaining_switches"] = set(record["remaining_switches"])
                result.append(snapshot)
        return result

    def delete_record(self, cookie):
        """Forget a directional path and delete its remaining switch rules."""
        record = self.records.pop(cookie, None)
        if record is None:
            return
        for switch in record["remaining_switches"]:
            dp = self.datapaths.get(switch)
            if dp is None:
                continue
            parser = dp.ofproto_parser
            ofp = dp.ofproto
            dp.send_msg(parser.OFPFlowMod(
                datapath=dp,
                cookie=cookie,
                cookie_mask=0xFFFFFFFFFFFFFFFF,
                table_id=ofp.OFPTT_ALL,
                command=ofp.OFPFC_DELETE,
                out_port=ofp.OFPP_ANY,
                out_group=ofp.OFPG_ANY,
                match=parser.OFPMatch(),
            ))

    def handle_flow_removed(self, switch, cookie):
        """If one path rule expires, retire the rest of that directional path.

        This keeps the record from describing an incomplete installed path.
        Future traffic can trigger a fresh route.
        """
        record = self.records.get(cookie)
        if record is None:
            return
        record["remaining_switches"].discard(switch)
        self.delete_record(cookie)

    def invalidate_host(self, mac):
        for cookie, record in list(self.records.items()):
            if mac.lower() in (record["source_mac"], record["destination_mac"]):
                self.delete_record(cookie)

    def invalidate_switch(self, switch):
        for cookie, record in list(self.records.items()):
            if switch in record["path"]:
                self.delete_record(cookie)
