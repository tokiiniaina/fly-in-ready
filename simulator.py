"""Turn-by-turn simulation: every drone moves closer to the end."""

from collections import Counter
from dataclasses import dataclass

from distances import DistanceMap
from graph import Graph, LinkKey
from map_data import MapData
from src_zone import ENTRY_COST

MAX_TURNS = 10000
UNLIMITED = 10 ** 9


@dataclass
class Drone:
    """One drone: its zone, and (origin, destination) while it flies."""

    drone_id: int
    zone: str
    flight: tuple[str, str] | None = None


class Simulator:
    """Plays the simulation and returns one text line per turn."""

    def __init__(self, data: MapData) -> None:
        """Prepare drones, distances and lookup tables."""
        assert data.start_hub is not None and data.end_hub is not None

        self._data = data
        self._start: str = data.start_hub
        self._end: str = data.end_hub
        self._graph = Graph(data)
        self._dist = DistanceMap(data, self._graph)
        self._drones = [
            Drone(i, self._start) for i in range(1, data.nb_drones + 1)
        ]
        # Free slots per zone (a drone flying to a zone already holds one).
        self._room = {n: z.max_drones for n, z in data.zones.items()}
        self._room[self._start] = UNLIMITED
        self._room[self._end] = UNLIMITED

    def run(self) -> list[str]:
        """Simulate until every drone is delivered."""
        if self._dist.to_end(self._start) is None:
            raise ValueError("the end zone cannot be reached")

        lines: list[str] = []
        while any(d.zone != self._end for d in self._drones):
            if len(lines) >= MAX_TURNS:
                raise ValueError("simulation does not finish")
            lines.append(" ".join(self._play_turn()))
        return lines

    def _distance(self, zone: str) -> int:
        """Distance to the end, or a huge number if unreachable."""
        distance = self._dist.to_end(zone)
        return UNLIMITED if distance is None else distance

    def _play_turn(self) -> list[str]:
        """Play one turn: landings first, then the closest drones."""
        links: Counter[LinkKey] = Counter()
        waiting = sorted(
            (d for d in self._drones
             if d.flight is None and d.zone != self._end),
            key=lambda d: (self._distance(d.zone), d.drone_id),
        )
        moves = [self._land(d, links) for d in self._drones if d.flight]

        for drone in waiting:
            target = self._choose(drone, links)
            if target is not None:
                moves.append(self._move(drone, target, links))
        return moves

    def _land(self, drone: Drone, links: Counter[LinkKey]) -> str:
        """End a flight to a restricted zone (it still uses the link)."""
        assert drone.flight is not None
        links[Graph.key(*drone.flight)] += 1
        drone.zone = drone.flight[1]
        drone.flight = None
        return f"D{drone.drone_id}-{drone.zone}"

    def _choose(self, drone: Drone, links: Counter[LinkKey]) -> str | None:
        """Best neighbor that is closer to the end and has room."""
        here = self._distance(drone.zone)
        options = [
            nxt for nxt in self._graph.neighbors(drone.zone)
            if self._distance(nxt) < here
            and self._room[nxt] > 0
            and self._link_is_free(drone.zone, nxt, links)
        ]
        return min(
            options,
            key=lambda nxt: self._rank(drone.zone, nxt),
            default=None,
        )

    def _link_is_free(
        self, first: str, second: str, links: Counter[LinkKey],
    ) -> bool:
        """Check that the link still has capacity this turn."""
        link = self._graph.link(first, second)
        return links[Graph.key(first, second)] < link.max_link_capacity

    def _rank(self, here: str, zone: str) -> tuple[int, bool, int, str]:
        """Sort key: total cost, priority first, widest passage, then name."""
        kind = self._data.zones[zone].zone_type
        width = min(
            self._graph.link(here, zone).max_link_capacity,
            self._room_max(zone),
        )
        return (
            ENTRY_COST[kind] + self._distance(zone),
            kind != "priority",
            -width,
            zone,
        )

    def _room_max(self, zone: str) -> int:
        """Total capacity of a zone (unlimited for start and end)."""
        if zone in (self._start, self._end):
            return UNLIMITED
        return self._data.zones[zone].max_drones

    def _move(self, drone: Drone, dst: str, links: Counter[LinkKey]) -> str:
        """Apply a move; a restricted zone starts a two-turn flight."""
        links[Graph.key(drone.zone, dst)] += 1
        self._room[drone.zone] += 1
        self._room[dst] -= 1

        if self._data.zones[dst].zone_type == "restricted":
            link = self._graph.link(drone.zone, dst)
            drone.flight = (drone.zone, dst)
            return f"D{drone.drone_id}-{link.zone1}-{link.zone2}"

        drone.zone = dst
        return f"D{drone.drone_id}-{dst}"
