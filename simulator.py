"""Plan each drone on the earliest free path, then print the turns."""

import heapq
import time

from models import ENTRY_COST, MapData

# A state is (zone number, turn). A move is (next zone, travel time,
# link number or -1 when waiting, penalty added by this move).
State = tuple[int, int]
Move = tuple[int, int, int, int]


class Simulator:
    """Plan the drones one by one, each on the earliest path left free.

    Flow: plan one drone -> reserve its zones and links -> next drone;
    then turn every path into the text lines of the turns.

    Speed: zones and links are plain numbers, and the reservations are
    integer counters, so the planning loop does no string work.
    """

    UNLIMITED = 10 ** 9
    CHECK_EVERY = 1000

    def __init__(self, data: MapData,
                 time_limit: float | None = None) -> None:
        """Number the zones and the links, and list the moves of each zone."""
        self._nb_drones = data.nb_drones
        self._time_limit = time_limit
        self._deadline: float | None = None
        start_name, end_name = data.hubs()
        self._names = sorted(data.zones)  # zone number = place in this list
        number = {name: i for i, name in enumerate(self._names)}
        self._start, self._end = number[start_name], number[end_name]

        # Neighbors of each zone as (zone number, link number); the link
        # number is the place of the connection in the file.
        neighbors: list[list[tuple[int, int]]] = [[] for _ in self._names]
        self._link_between: dict[tuple[int, int], int] = {}
        for link, conn in enumerate(data.connections):
            first, second = number[conn.zone1], number[conn.zone2]
            neighbors[first].append((second, link))
            neighbors[second].append((first, link))
            self._link_between[(first, second)] = link
            self._link_between[(second, first)] = link
        self._link_name = [f"{c.zone1}-{c.zone2}" for c in data.connections]
        self._link_capacity = [c.max_link_capacity for c in data.connections]

        # Zones from which the end can be reached without a blocked zone.
        reachable = {self._end}
        todo = [self._end]
        while todo:
            for neighbor, _ in neighbors[todo.pop()]:
                kind = data.zones[self._names[neighbor]].zone_type
                if neighbor not in reachable and kind != "blocked":
                    reachable.add(neighbor)
                    todo.append(neighbor)
        self._reachable_start = self._start in reachable

        # Every zone can hold max_drones drones, except start and end.
        self._zone_limit = [
            self.UNLIMITED if zone in (self._start, self._end)
            else data.zones[name].max_drones
            for zone, name in enumerate(self._names)]
        # Moves of each zone: waiting first, then one move per neighbor.
        # Waiting is free in the start zone and costs 1 penalty elsewhere.
        # Entering a priority zone is free, any other zone costs 1 penalty.
        self._moves: list[list[Move]] = []
        for zone in range(len(self._names)):
            moves = [(zone, 1, -1, int(zone != self._start))]
            for neighbor, link in neighbors[zone]:
                if neighbor in reachable:
                    kind = data.zones[self._names[neighbor]].zone_type
                    moves.append((neighbor, ENTRY_COST[kind], link,
                                  int(kind != "priority")))
            self._moves.append(moves)
        # Drones present in each zone / on each link, turn by turn.
        self._zone_use: list[dict[int, int]] = [{} for _ in self._names]
        self._link_use: list[dict[int, int]] = [{} for _ in self._link_name]

    def run(self) -> list[str]:
        """Return one text line per turn."""
        if not self._reachable_start:
            raise ValueError("the end zone cannot be reached")
        if self._time_limit is not None:
            self._deadline = time.monotonic() + self._time_limit
        paths = []
        for _ in range(self._nb_drones):
            self._check_time()
            path = self._plan()
            self._reserve(path)
            paths.append(path)
        return self._to_lines(paths)

    def _plan(self) -> list[State]:
        """Find the earliest path of one drone (Dijkstra on zone and turn).

        Paths are compared by turn first, then by penalty (a low penalty
        means fewer waits and more priority zones), then by zone number.
        """
        best_penalty = {(self._start, 0): 0}
        came_from: dict[State, State] = {}
        queue = [(0, 0, self._start)]  # (turn, penalty, zone)
        pops = 0
        while queue:
            pops += 1
            if pops % self.CHECK_EVERY == 0:
                self._check_time()
            turn, penalty, zone = heapq.heappop(queue)
            if penalty > best_penalty[(zone, turn)]:
                continue  # a better way to this state was found already
            if zone == self._end:
                return self._trace(came_from, (zone, turn))
            for next_zone, travel, link, extra in self._moves[zone]:
                arrival = turn + travel
                if not self._zone_has_room(next_zone, arrival):
                    continue
                if link >= 0 and not self._link_has_room(
                        link, turn + 1, arrival):
                    continue
                state = (next_zone, arrival)
                if penalty + extra < best_penalty.get(state, self.UNLIMITED):
                    best_penalty[state] = penalty + extra
                    came_from[state] = (zone, turn)
                    heapq.heappush(
                        queue, (arrival, penalty + extra, next_zone))
        raise ValueError("the end zone cannot be reached")

    def _check_time(self) -> None:
        """Raise an error once the time limit is exceeded."""
        if self._deadline is not None and time.monotonic() > self._deadline:
            raise ValueError("time limit exceeded, simulation aborted")

    def _zone_has_room(self, zone: int, turn: int) -> bool:
        """Check that the zone is not full at this turn."""
        return self._zone_use[zone].get(turn, 0) < self._zone_limit[zone]

    def _link_has_room(self, link: int, first_turn: int, last_turn: int
                       ) -> bool:
        """Check that the link has room on every turn of the crossing."""
        use = self._link_use[link]
        capacity = self._link_capacity[link]
        for turn in range(first_turn, last_turn + 1):
            if use.get(turn, 0) >= capacity:
                return False
        return True

    @staticmethod
    def _trace(came_from: dict[State, State], state: State) -> list[State]:
        """Walk back from the end state to the start state."""
        path = [state]
        while state in came_from:
            state = came_from[state]
            path.append(state)
        path.reverse()
        return path

    def _reserve(self, path: list[State]) -> None:
        """Reserve the zones and links used by a planned path."""
        for (zone, begin), (next_zone, arrival) in zip(path, path[1:]):
            zone_use = self._zone_use[next_zone]
            zone_use[arrival] = zone_use.get(arrival, 0) + 1
            if next_zone != zone:
                link_use = self._link_use[self._link_between[
                    (zone, next_zone)]]
                for turn in range(begin + 1, arrival + 1):
                    link_use[turn] = link_use.get(turn, 0) + 1

    def _to_lines(self, paths: list[list[State]]) -> list[str]:
        """Write the moves of every path, one text line per turn."""
        turns: dict[int, list[str]] = {}
        for drone, path in enumerate(paths, start=1):
            for (zone, begin), (next_zone, end) in zip(path, path[1:]):
                if next_zone == zone:
                    continue  # the drone waits: nothing is printed
                if end - begin == 2:  # flying toward a restricted zone
                    name = self._link_name[self._link_between[
                        (zone, next_zone)]]
                    turns.setdefault(begin + 1, []).append(f"D{drone}-{name}")
                turns.setdefault(end, []).append(
                    f"D{drone}-{self._names[next_zone]}")
        return [" ".join(turns.get(t, [])) for t in range(1, max(turns) + 1)]