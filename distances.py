"""Distance of every zone to the end zone using reverse Dijkstra."""

import heapq

from graph import Graph
from map_data import MapData
from src_zone import ENTRY_COST


class DistanceMap:
    """Store the shortest distance from every zone to the end."""

    def __init__(self, data: MapData, graph: Graph) -> None:
        """Build the reverse Dijkstra distance table."""
        self._data = data
        self._graph = graph
        self._dist: dict[str, int] = self._build()

    def _build(self) -> dict[str, int]:
        """Return the distance to the end for every reachable zone."""
        end = self._data.end_hub
        zones = self._data.zones

        if end is None or zones[end].zone_type not in ENTRY_COST:
            return {}

        distances: dict[str, int] = {end: 0}
        queue: list[tuple[int, str]] = [(0, end)]

        while queue:
            distance, zone = heapq.heappop(queue)

            if distance > distances[zone]:
                continue

            candidate = distance + ENTRY_COST[zones[zone].zone_type]

            for previous in self._graph.neighbors(zone):
                if zones[previous].zone_type not in ENTRY_COST:
                    continue

                if candidate < distances.get(previous, candidate + 1):
                    distances[previous] = candidate
                    heapq.heappush(queue, (candidate, previous))

        return distances

    def to_end(self, zone: str) -> int | None:
        """Return the distance to the end, or None if unreachable."""
        return self._dist.get(zone)
