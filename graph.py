"""Adjacency of the map: who is connected to whom."""

from map_data import MapData
from src_connection import Connection

LinkKey = tuple[str, str]


class Graph:
    """Store the neighbors of every zone and the connection of every link."""

    def __init__(self, data: MapData) -> None:
        """Index every connection of the map in both directions."""
        self._neighbors: dict[str, list[str]] = {
            name: [] for name in data.zones
        }
        self._links: dict[LinkKey, Connection] = {}

        for connection in data.connections:
            first, second = connection.zone1, connection.zone2
            self._neighbors[first].append(second)
            self._neighbors[second].append(first)
            self._links[self.key(first, second)] = connection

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
