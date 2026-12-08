"""Plan each drone on the earliest free path, then print the turns."""

import heapq
from collections import Counter, defaultdict
from collections.abc import Iterator

from models import ENTRY_COST, Connection, Link, MapData

State = tuple[str, int]  # (zone, turn)


class Graph:
    """The neighbors of every zone and the connection of every link."""

    def __init__(self, data: MapData) -> None:
        """Index every connection of the map in both directions."""
        self._zones = data.zones
        self._neighbors: dict[str, list[str]] = {n: [] for n in data.zones}
        self._links: dict[Link, Connection] = {}
        for conn in data.connections:
            self._neighbors[conn.zone1].append(conn.zone2)
            self._neighbors[conn.zone2].append(conn.zone1)
            self._links[conn.link] = conn

    def neighbors(self, zone: str) -> list[str]:
        """Return the zones directly connected to a zone."""
        return self._neighbors[zone]

    def link(self, first: str, second: str) -> Connection:
        """Return the connection between two zones."""
        return self._links[frozenset((first, second))]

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


class Simulator:
    """Plan the drones one by one, each on the earliest path left free.

    Flow: plan one drone -> reserve its zones and links -> next drone;
    then turn every path into the text lines of the turns.
    """

    UNLIMITED = 10 ** 9

    def __init__(self, data: MapData) -> None:
        """Prepare the graph, the reachable zones and empty reservations."""
        self._data = data
        self._start, self._end = data.hubs()
        self._graph = Graph(data)
        self._reachable = self._graph.reachable_from(self._end)
        self._zone_use: Counter[State] = Counter()
        self._link_use: Counter[tuple[Link, int]] = Counter()

    def run(self) -> list[str]:
        """Return one text line per turn."""
        if self._start not in self._reachable:
            raise ValueError("the end zone cannot be reached")
        paths = []
        for _ in range(self._data.nb_drones):
            path = self._plan()
            self._reserve(path)
            paths.append(path)
        return self._to_lines(paths)

    # ---------- Planning ----------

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
            if nxt not in self._reachable:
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

    def _link_is_free(self, first: str, second: str, begin: int,
                      end: int) -> bool:
        """Check that the link has room on every turn of the crossing."""
        link = frozenset((first, second))
        capacity = self._graph.link(first, second).max_link_capacity
        return all(self._link_use[(link, turn)] < capacity
                   for turn in range(begin, end + 1))

    def _reserve(self, path: list[State]) -> None:
        """Mark the zones and links used by a planned path."""
        for (zone, begin), (nxt, end) in zip(path, path[1:]):
            self._zone_use[(nxt, end)] += 1
            if nxt != zone:
                link = frozenset((zone, nxt))
                for turn in range(begin + 1, end + 1):
                    self._link_use[(link, turn)] += 1

    # ---------- Output ----------

    def _to_lines(self, paths: list[list[State]]) -> list[str]:
        """Write the moves of every path, one text line per turn."""
        turns: defaultdict[int, list[str]] = defaultdict(list)
        for drone_id, path in enumerate(paths, start=1):
            for turn, move in self._moves(path):
                turns[turn].append(f"D{drone_id}-{move}")
        return [" ".join(turns[t]) for t in range(1, max(turns) + 1)]

    def _moves(self, path: list[State]) -> Iterator[tuple[int, str]]:
        """Yield (turn, text) for every move of a path (waits are skipped)."""
        for (zone, begin), (nxt, end) in zip(path, path[1:]):
            if nxt == zone:
                continue
            if end - begin == 2:
                link = self._graph.link(zone, nxt)
                yield begin + 1, f"{link.zone1}-{link.zone2}"
            yield end, nxt
