# host_tracker.py
"""
STEP 4: REMEMBER HOST LOCATIONS.

Store:
    host MAC address -> (switch ID, port number)

This file does not depend on Ryu or other project files.
"""


class HostTracker:
    """Remember where each host is connected."""

    def __init__(self):
        self.hosts = {}

    def learn(self, mac, switch_id, port):
        """
        Record or update a host's location.

        Return True if the host is new or its location changed.
        Return False if the stored location is already the same.
        """
        mac = mac.lower()
        new_location = (switch_id, port)

        if self.hosts.get(mac) == new_location:
            return False

        self.hosts[mac] = new_location
        return True

    def get_location(self, mac):
        """
        Return (switch_id, port) for a known host.
        Return None if the host is unknown.
        """
        return self.hosts.get(mac.lower())

    def remove(self, mac):
        """
        Remove a host.

        Return True if it existed, otherwise False.
        """
        mac = mac.lower()

        if mac not in self.hosts:
            return False

        del self.hosts[mac]
        return True

    def count_hosts(self):
        """Return the number of known hosts."""
        return len(self.hosts)