"""Plan each drone on the earliest free path, then print the turns."""

import heapq
from collections import Counter, defaultdict
from collections.abc import Iterator

from distances import DistanceMap
from graph import Graph, LinkKey
from map_data import MapData
from zone import ENTRY_COST

State = tuple[str, int]  # (zone, turn): where a drone is after that turn


class Simulator:
    """Plan the drones one by one, each on the earliest path left free."""

    UNLIMITED = 10 ** 9

    def __init__(self, data: MapData) -> None:
        """Prepare the graph, the distances and empty reservations."""
        assert data.start_hub is not None and data.end_hub is not None
        self._data = data
        self._start = data.start_hub
        self._end = data.end_hub
        self._graph = Graph(data)
        self._dist = DistanceMap(data, self._graph)
        self._zone_use: Counter[State] = Counter()
        self._link_use: Counter[tuple[LinkKey, int]] = Counter()

    def run(self) -> list[str]:
        """Return one text line per turn."""
        if self._dist.to_end(self._start) is None:
            raise ValueError("the end zone cannot be reached")

        turns: defaultdict[int, list[str]] = defaultdict(list)
        for drone_id in range(1, self._data.nb_drones + 1):
            path = self._plan()
            self._reserve(path)
            for turn, move in self._moves(path):
                turns[turn].append(f"D{drone_id}-{move}")
        return [" ".join(turns[t]) for t in range(1, max(turns) + 1)]

    def _plan(self) -> list[State]:
        """Find the earliest path of one drone (Dijkstra on zone, turn)."""
        cost = {(self._start, 0): 0}
        parent: dict[State, State] = {}
        queue = [(0, 0, self._start)]  # (turn, penalty, zone)

        while queue:
            turn, penalty, zone = heapq.heappop(queue)
            if penalty > cost[(zone, turn)]:
                continue
            if zone == self._end:
                return self._trace(parent, (zone, turn))

            for state, extra in self._options(zone, turn):
                new = penalty + extra
                if new < cost.get(state, self.UNLIMITED):
                    cost[state] = new
                    parent[state] = (zone, turn)
                    heapq.heappush(queue, (state[1], new, state[0]))

        raise ValueError("the end zone cannot be reached")

    @staticmethod
    def _trace(parent: dict[State, State], state: State) -> list[State]:
        """Walk back from the end state to the start state."""
        path = [state]
        while state in parent:
            state = parent[state]
            path.append(state)
        return path[::-1]

    def _options(self, zone: str, turn: int) -> Iterator[tuple[State, int]]:
        """Yield each state reachable from here, with its penalty.

        Waiting outside the start costs 1 (it blocks other drones).
        Entering a zone costs 1, unless it is a priority zone.
        """
        if self._has_room(zone, turn + 1):
            yield (zone, turn + 1), int(zone != self._start)

        for nxt in self._graph.neighbors(zone):
            if self._dist.to_end(nxt) is None:
                continue
            kind = self._data.zones[nxt].zone_type
            arrival = turn + ENTRY_COST[kind]
            if (self._link_is_free(zone, nxt, turn + 1, arrival)
                    and self._has_room(nxt, arrival)):
                yield (nxt, arrival), int(kind != "priority")

    def _has_room(self, zone: str, turn: int) -> bool:
        """Check that the zone is not full after this turn."""
        if zone in (self._start, self._end):
            return True
        return self._zone_use[(zone, turn)] < self._data.zones[zone].max_drones

    def _link_is_free(
        self, first: str, second: str, begin: int, end: int,
    ) -> bool:
        """Check that the link has room on every turn of the crossing."""
        key = Graph.key(first, second)
        capacity = self._graph.link(first, second).max_link_capacity
        return all(
            self._link_use[(key, turn)] < capacity
            for turn in range(begin, end + 1)
        )

    def _reserve(self, path: list[State]) -> None:
        """Mark the zones and links used by a planned path."""
        for (zone, begin), (nxt, end) in zip(path, path[1:]):
            self._zone_use[(nxt, end)] += 1
            if nxt != zone:
                for turn in range(begin + 1, end + 1):
                    self._link_use[(Graph.key(zone, nxt), turn)] += 1

    def _moves(self, path: list[State]) -> Iterator[tuple[int, str]]:
        """Yield (turn, text) for every move of a path (waits are skipped)."""
        for (zone, begin), (nxt, end) in zip(path, path[1:]):
            if nxt == zone:
                continue
            if end - begin == 2:
                link = self._graph.link(zone, nxt)
                yield begin + 1, f"{link.zone1}-{link.zone2}"
            yield end, nxt
