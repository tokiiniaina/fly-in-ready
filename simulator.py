"""Plan each drone on the earliest free path, then print the turns."""

import heapq
from collections import defaultdict
from collections.abc import Iterator

from models import ENTRY_COST, Connection, Link, MapData

State = tuple[str, int]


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

    Speed: zones and links are numbered once, and the reservations are
    plain integer counters, so the inner loop does no string or
    frozenset work. A state (zone, turn) is stored as `turn * zones + zone`.
    """

    UNLIMITED = 10 ** 9

    def __init__(self, data: MapData) -> None:
        """Number the zones and links, and prepare empty reservations."""
        self._data = data
        self._start, self._end = data.hubs()
        graph = Graph(data)
        self._graph = graph
        reachable = graph.reachable_from(self._end)
        self._ok = self._start in reachable
        # Numbering in name order: comparing numbers == comparing names.
        self._names = sorted(data.zones)
        number = {name: i for i, name in enumerate(self._names)}
        self._number = number
        self._count = len(self._names)
        self._start_id = number[self._start]
        self._end_id = number[self._end]
        self._limit = [
            self.UNLIMITED if name in (self._start, self._end)
            else data.zones[name].max_drones for name in self._names]
        self._zone_use: list[dict[int, int]] = [{} for _ in self._names]
        # For each zone, its useful exits: (zone, entry cost, link, penalty).
        self._exits: list[list[tuple[int, int, int, int]]] = []
        self._link_use: list[dict[int, int]] = []
        self._link_capacity: list[int] = []
        link_number: dict[Link, int] = {}
        for name in self._names:
            exits = []
            for nxt in graph.neighbors(name):
                if nxt not in reachable:
                    continue
                link = frozenset((name, nxt))
                if link not in link_number:
                    link_number[link] = len(link_number)
                    self._link_use.append({})
                    self._link_capacity.append(
                        graph.link(name, nxt).max_link_capacity)
                kind = data.zones[nxt].zone_type
                exits.append((number[nxt], ENTRY_COST[kind],
                              link_number[link], int(kind != "priority")))
            self._exits.append(exits)

    def run(self) -> list[str]:
        """Return one text line per turn."""
        if not self._ok:
            raise ValueError("the end zone cannot be reached")
        paths = []
        for _ in range(self._data.nb_drones):
            path = self._plan()
            self._reserve(path)
            paths.append(path)
        return self._to_lines(paths)

    def _plan(self) -> list[State]:
        """Find the earliest path of one drone (Dijkstra on zone, turn)."""
        count, start, end = self._count, self._start_id, self._end_id
        zone_use, link_use = self._zone_use, self._link_use
        limit, capacity, exits = (
            self._limit, self._link_capacity, self._exits)
        push, pop = heapq.heappush, heapq.heappop
        cost = {start: 0}
        parent: dict[int, int] = {}
        queue = [(0, 0, start)]  # (turn, penalty, zone)

        while queue:
            turn, penalty, zone = pop(queue)
            key = turn * count + zone
            if penalty > cost[key]:
                continue
            if zone == end:
                return self._trace(parent, key)
            later = turn + 1

            if zone_use[zone].get(later, 0) < limit[zone]:
                new_key = key + count
                new = penalty + (zone != start)
                if new < cost.get(new_key, self.UNLIMITED):
                    cost[new_key] = new
                    parent[new_key] = key
                    push(queue, (later, new, zone))

            for nxt, steps, link, extra in exits[zone]:
                arrival = turn + steps
                if zone_use[nxt].get(arrival, 0) >= limit[nxt]:
                    continue
                used, room = link_use[link], capacity[link]
                if used.get(later, 0) >= room or (
                        steps == 2 and used.get(arrival, 0) >= room):
                    continue
                new_key = arrival * count + nxt
                new = penalty + extra
                if new < cost.get(new_key, self.UNLIMITED):
                    cost[new_key] = new
                    parent[new_key] = key
                    push(queue, (arrival, new, nxt))

        raise ValueError("the end zone cannot be reached")

    def _trace(self, parent: dict[int, int], key: int) -> list[State]:
        """Walk back from the end state to the start state."""
        count, names = self._count, self._names
        path = [(names[key % count], key // count)]
        while key in parent:
            key = parent[key]
            path.append((names[key % count], key // count))
        return path[::-1]

    def _reserve(self, path: list[State]) -> None:
        """Mark the zones and links used by a planned path."""
        number = self._number
        for (zone, begin), (nxt, end) in zip(path, path[1:]):
            use = self._zone_use[number[nxt]]
            use[end] = use.get(end, 0) + 1
            if nxt != zone:
                link = self._link_of(number[zone], number[nxt])
                used = self._link_use[link]
                for turn in range(begin + 1, end + 1):
                    used[turn] = used.get(turn, 0) + 1

    def _link_of(self, first: int, second: int) -> int:
        """Return the number of the link between two zones."""
        for nxt, _, link, _ in self._exits[first]:
            if nxt == second:
                return link
        raise ValueError("no link between these zones")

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
