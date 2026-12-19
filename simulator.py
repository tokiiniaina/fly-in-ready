"""Plan each drone on the earliest free path, then print the turns."""

import heapq
import time
from collections import defaultdict
from collections.abc import Iterator

from models import ENTRY_COST, Connection, Link, MapData

State = tuple[str, int]
IdState = tuple[int, int]


class SimulationTimeout(ValueError):
    """The simulation took longer than the allowed time."""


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
    CHECK_EVERY = 1000

    def __init__(self, data: MapData,
                 time_limit: float | None = None) -> None:
        """Number the zones and links, and prepare empty reservations."""
        self._data = data
        self._time_limit = time_limit
        self._deadline: float | None = None
        self._start, self._end = data.hubs()
        graph = Graph(data)
        self._graph = graph
        reachable = graph.reachable_from(self._end)
        self._ok = self._start in reachable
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
        if self._time_limit is not None:
            self._deadline = time.monotonic() + self._time_limit
        paths = []
        for _ in range(self._data.nb_drones):
            self._check_time()
            path = self._plan()
            self._reserve(path)
            paths.append(path)
        return self._to_lines(paths)

    def _plan(self) -> list[State]:
        """Find the earliest path of one drone (Dijkstra on zone, turn)."""
        start_id, end_id = self._start_id, self._end_id

        initial_state = (start_id, 0)
        best_penalty: dict[IdState, int] = {initial_state: 0}
        previous_state: dict[IdState, IdState] = {}
        queue = [(0, 0, start_id)]
        pops = 0

        while queue:
            pops += 1
            if pops % self.CHECK_EVERY == 0:
                self._check_time()
            turn, penalty, zone_id = heapq.heappop(queue)
            current_state = (zone_id, turn)

            if penalty > best_penalty[current_state]:
                continue
            if zone_id == end_id:
                return self._trace(previous_state, current_state)

            next_turn = turn + 1
            if self._zone_has_room(zone_id, next_turn):
                wait_state = (zone_id, next_turn)
                wait_penalty = penalty if zone_id == start_id else penalty + 1
                if wait_penalty < best_penalty.get(wait_state, self.UNLIMITED):
                    best_penalty[wait_state] = wait_penalty
                    previous_state[wait_state] = current_state
                    heapq.heappush(queue, (next_turn, wait_penalty, zone_id))

            for (
                next_zone, travel_time, link_id, extra_cost
            ) in self._exits[zone_id]:
                arrival_turn = turn + travel_time
                if not self._zone_has_room(next_zone, arrival_turn):
                    continue
                if not self._link_has_room(link_id, next_turn, arrival_turn):
                    continue
                next_state = (next_zone, arrival_turn)
                move_penalty = penalty + extra_cost
                if move_penalty < best_penalty.get(next_state, self.UNLIMITED):
                    best_penalty[next_state] = move_penalty
                    previous_state[next_state] = current_state
                    heapq.heappush(
                        queue, (arrival_turn, move_penalty, next_zone))

        raise ValueError("the end zone cannot be reached")

    def _check_time(self) -> None:
        """Raise SimulationTimeout once the time limit is exceeded."""
        if (self._deadline is not None
                and time.monotonic() > self._deadline):
            raise SimulationTimeout(
                "time limit exceeded, simulation aborted")

    def _zone_has_room(self, zone: int, turn: int) -> bool:
        """Check that the zone is not full at this turn."""
        return self._zone_use[zone].get(turn, 0) < self._limit[zone]

    def _link_has_room(
        self, link: int, first_turn: int, last_turn: int,
    ) -> bool:
        """Check that the link has room on every turn of the crossing."""
        capacity = self._link_capacity[link]
        for turn in range(first_turn, last_turn + 1):
            if self._link_use[link].get(turn, 0) >= capacity:
                return False
        return True

    def _trace(
        self, came_from: dict[IdState, IdState], state: IdState,
    ) -> list[State]:
        """Walk back from the end state, then convert ids to zone names."""
        path = [state]
        while state in came_from:
            state = came_from[state]
            path.append(state)
        path.reverse()
        return [(self._names[zone], turn) for zone, turn in path]

    def _reserve(self, path: list[State]) -> None:
        """Reserve the zones and links used by a planned path."""

        zone_ids = self._number

        for (current, start_turn), (next_zone, arrival_turn) in zip(
            path,
            path[1:],
        ):
            zone_usage = self._zone_use[zone_ids[next_zone]]
            zone_usage[arrival_turn] = zone_usage.get(arrival_turn, 0) + 1

            if next_zone != current:
                link_id = self._link_of(
                    zone_ids[current],
                    zone_ids[next_zone]
                )

                link_usage = self._link_use[link_id]

                for turn in range(start_turn + 1, arrival_turn + 1):
                    link_usage[turn] = link_usage.get(turn, 0) + 1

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
