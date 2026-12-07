import time

def calculate_throughput(previous_bytes, current_bytes, elapsed_time):

    if elapsed_time <= 0:
        return 0.0

    bytes_transmitted = current_bytes - previous_bytes

    if bytes_transmitted < 0:
        return 0.0

    bits_transmitted = bytes_transmitted * 8

    return bits_transmitted / elapsed_time


def calculate_utilization(throughput, capacity_mbps):

    if capacity_mbps <= 0:
        return 0.0

    capacity_bps = capacity_mbps * 1000000

    utilization = throughput / capacity_bps

    return max(0.0, min(utilization, 1.0))



class StatisticsMonitor:

    def __init__(self):
        self.previous_stats = {}

    def reset_port(self, switch_id, port_no):

        key = (switch_id, port_no)

        self.previous_stats.pop(key, None)

    def reset_switch(self, switch_id):

        for key in list(self.previous_stats):

            if key[0] == switch_id:

                self.previous_stats.pop(key, None)


    def reset_port(self, switch_id, port_no):

        key = (switch_id, port_no)

        self.previous_stats.pop(key, None)

    def reset_switch(self, switch_id):

        for key in list(self.previous_stats):

            if key[0] == switch_id:

                self.previous_stats.pop(key, None)

    
    def request_port_stats(self, datapath):

        ofproto = datapath.ofproto

        parser = datapath.ofproto_parser

        request = parser.OFPPortStatsRequest(
            datapath,
            0,
            ofproto.OFPP_ANY
        )

        datapath.send_msg(request)
    
    def poll_statistics(self, datapaths, interval=1):

        from ryu.lib import hub

        while True:

            for datapath in list(datapaths.values()):

                self.request_port_stats(datapath)

            hub.sleep(interval)

    def process_port_stats_reply(self, msg, port_capacities):

        switch_id = msg.datapath.id

        timestamp = time.monotonic()

        results = {}

        for stat in msg.body:

            port_no = stat.port_no
            tx_bytes = stat.tx_bytes

            key = (switch_id, port_no)

            # Ignore ports that are not being monitored
            if key not in port_capacities:
                continue

            capacity_mbps = port_capacities[key]

            utilization = self.update_port_stats(
                switch_id,
                port_no,
                tx_bytes,
                timestamp,
                capacity_mbps
            )

            if utilization is not None:
                results[key] = utilization

        return results

    def update_graph_utilization(self, graph, results, port_to_neighbor):

        for key, utilization in results.items():

            switch_id, port_no = key

            if key not in port_to_neighbor:
                continue

            neighbor_id = port_to_neighbor[key]

            graph.set_utilization(
                switch_id,
                neighbor_id,
                utilization
            )


    def update_port_stats(self, switch_id, port_no,
                          tx_bytes, timestamp, capacity_mbps):

        key = (switch_id, port_no)

        # First reading: store it for future use
        if key not in self.previous_stats:

            self.previous_stats[key] = (tx_bytes, timestamp)

            return None

        # Retrieve previous reading
        previous_bytes, previous_time = self.previous_stats[key]

        # Calculate elapsed time
        elapsed_time = timestamp - previous_time

        if elapsed_time <= 0:
            return None

        # Store the latest reading
        self.previous_stats[key] = (tx_bytes, timestamp)

        # Skip the interval if the counter has reset
        if tx_bytes < previous_bytes:
            return None

        # Calculate throughput
        throughput = calculate_throughput(
            previous_bytes,
            tx_bytes,
            elapsed_time
        )

        # Calculate utilization
        utilization = calculate_utilization(
            throughput,
            capacity_mbps
        )

        return utilization


if __name__ == "__main__":

    monitor = StatisticsMonitor()

    result1 = monitor.update_port_stats(
        1, 2, 100000, 0, 10
    )

    print("First reading:", result1)

    result2 = monitor.update_port_stats(
        1, 2, 600000, 1, 10
    )

    print("Second reading:", result2)

    print("Utilization:", result2 * 100, "%")
