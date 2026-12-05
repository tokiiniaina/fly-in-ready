"""Validate a simulator output independently from the simulator."""

import re
from collections import Counter
from dataclasses import dataclass

from map_data import MapData

Link = frozenset[str]


@dataclass
class DroneState:
    """Zone of a drone, and (origin, target) while it flies."""

    zone: str
    flight: tuple[str, str] | None = None


class OutputChecker:
    """Replay output lines and check every map constraint."""

    def __init__(self, data: MapData) -> None:
        """Index the links and put every drone in the start zone."""
        if data.start_hub is None or data.end_hub is None:
            raise ValueError("the map needs a start_hub and an end_hub")
        self._zones = data.zones
        self._start = data.start_hub
        self._end = data.end_hub
        self._capacity: dict[Link, int] = {
            frozenset((c.zone1, c.zone2)): c.max_link_capacity
            for c in data.connections
        }
        self._drones = {
            number: DroneState(self._start)
            for number in range(1, data.nb_drones + 1)
        }

    def check(self, lines: list[str]) -> None:
        """Replay all lines and raise ValueError for an invalid output."""
        for turn, line in enumerate(lines, start=1):
            try:
                self._check_turn(line)
            except ValueError as error:
                raise ValueError(f"turn {turn}: {error}") from None

        for number, drone in self._drones.items():
            if drone.zone != self._end:
                raise ValueError(
                    f"after turn {len(lines)}: D{number} was not delivered")

    def _check_turn(self, line: str) -> None:
        """Apply one line to the drones, then check the capacities."""
        if all(d.zone == self._end for d in self._drones.values()):
            raise ValueError("simulation continues after delivery")

        moves = self._parse(line)
        links: Counter[Link] = Counter()

        for number, drone in self._drones.items():
            token = moves.get(number)
            if drone.flight is not None:
                self._land(number, drone, token, links)
            elif token is None:
                continue
            elif drone.zone == self._end:
                raise ValueError(f"D{number} moves after delivery")
            elif "-" in token:
                self._take_off(number, drone, token, links)
            else:
                self._walk(number, drone, token, links)

        self._check_capacities(links)

    def _parse(self, line: str) -> dict[int, str]:
        """Read 'D<id>-<destination>' tokens into {id: destination}."""
        moves: dict[int, str] = {}
        for token in line.split():
            match = re.fullmatch(r"D([0-9]+)-(.+)", token)
            if match is None:
                raise ValueError(f"invalid movement '{token}'")
            number = int(match[1])
            if number not in self._drones:
                raise ValueError(f"unknown drone D{number}")
            if number in moves:
                raise ValueError(f"D{number} moves twice")
            moves[number] = match[2]
        return moves

    def _hop(
        self, number: int, source: str, target: str, links: Counter[Link],
    ) -> str:
        """Check one hop, count its link and return the target zone type."""
        link = frozenset((source, target))
        if link not in self._capacity:
            raise ValueError(
                f"D{number} cannot go from '{source}' to '{target}'")
        if self._zones[target].zone_type == "blocked":
            raise ValueError(f"D{number} enters blocked zone '{target}'")
        links[link] += 1
        return self._zones[target].zone_type

    def _walk(
        self, number: int, drone: DroneState, target: str,
        links: Counter[Link],
    ) -> None:
        """Ordinary move: one turn, never into a restricted zone."""
        if self._hop(number, drone.zone, target, links) == "restricted":
            raise ValueError(
                f"D{number} must use '{drone.zone}-{target}' "
                f"to enter restricted zone '{target}'")
        drone.zone = target

    def _take_off(
        self, number: int, drone: DroneState, token: str,
        links: Counter[Link],
    ) -> None:
        """First turn of a flight: the token is '<zone1>-<zone2>'."""
        ends = token.split("-")
        if len(ends) != 2 or drone.zone not in ends:
            raise ValueError(
                f"D{number} cannot use '{token}' from '{drone.zone}'")
        target = ends[1] if ends[0] == drone.zone else ends[0]
        if self._hop(number, drone.zone, target, links) != "restricted":
            raise ValueError(
                f"D{number}: only restricted zones use a flight token")
        drone.flight = (drone.zone, target)

    def _land(
        self, number: int, drone: DroneState, token: str | None,
        links: Counter[Link],
    ) -> None:
        """Second turn of a flight: the drone must land, no waiting."""
        assert drone.flight is not None
        target = drone.flight[1]
        if token != target:
            raise ValueError(f"D{number} must land in '{target}'")
        links[frozenset(drone.flight)] += 1
        drone.zone, drone.flight = target, None

    def _check_capacities(self, links: Counter[Link]) -> None:
        """Check zone and link capacities after the turn."""
        in_zone = Counter(
            d.zone for d in self._drones.values() if d.flight is None
        )
        for zone, count in in_zone.items():
            limit = self._zones[zone].max_drones
            if zone not in (self._start, self._end) and count > limit:
                raise ValueError(
                    f"zone '{zone}' contains {count} drones, "
                    f"maximum is {limit}")

        for link, count in links.items():
            if count > self._capacity[link]:
                name = "-".join(sorted(link))
                raise ValueError(
                    f"link '{name}' carries {count} drones, "
                    f"maximum is {self._capacity[link]}")
