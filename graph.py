"""Adjacency of the map: who is connected to whom."""

from connection import Connection
from map_data import MapData

LinkKey = tuple[str, str]


class Graph:
    """Store the neighbors of every zone and the connection of every link."""

    def __init__(self, data: MapData) -> None:
        """Index every connection of the map in both directions."""
        self._zones = data.zones
        self._neighbors: dict[str, list[str]] = {
            name: [] for name in data.zones
        }
        self._links: dict[LinkKey, Connection] = {}

        for link in data.connections:
            self._neighbors[link.zone1].append(link.zone2)
            self._neighbors[link.zone2].append(link.zone1)
            self._links[self.key(link.zone1, link.zone2)] = link

    @staticmethod
    def key(first: str, second: str) -> LinkKey:
        """Return one stable key for a link, in either direction."""
        return (first, second) if first < second else (second, first)

    def neighbors(self, zone: str) -> list[str]:
        """Return the zones directly connected to a zone."""
        return self._neighbors[zone]

    def link(self, first: str, second: str) -> Connection:
        """Return the connection between two zones."""
        return self._links[self.key(first, second)]

    def reachable_from(self, start: str) -> set[str]:
        """Return the zones reachable from start without a blocked zone."""
        seen = {start}
        todo = [start]
        while todo:
            for nxt in self._neighbors[todo.pop()]:
                if nxt not in seen and self._zones[nxt].zone_type != "blocked":
                    seen.add(nxt)
                    todo.append(nxt)
        return seen
