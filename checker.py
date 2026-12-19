"""Replay a simulator output and check every constraint of the map.

Independent from the simulator: it only reads the map and the printed
lines. `Replay` follows the drones turn by turn (and refuses an illegal
move); `OutputChecker` adds the capacity rules on top of it.
"""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from models import Link, MapData

MOVE = re.compile(r"D([0-9]+)-(.+)")


@dataclass
class DroneState:
    """Zone of a drone (its origin while it flies), and the flight."""

    zone: str
    flight: tuple[str, str] | None = None


@dataclass(frozen=True, slots=True)
class DroneSnapshot:
    """Where one drone is: in a zone, or flying (zone is then None)."""

    drone_id: int
    zone: str | None
    flight: tuple[str, str] | None = None


@dataclass(frozen=True, slots=True)
class TurnState:
    """The whole fleet after a turn (turn 0 is the start)."""

    drones: tuple[DroneSnapshot, ...]
    moved: frozenset[int]
    delivered: int


class Replay:
    """Apply the output lines to the drones, one turn at a time."""

    def __init__(self, data: MapData) -> None:
        """Index the links and put every drone in the start zone."""
        self.start, self.end = data.hubs()
        self.zones = data.zones
        self.capacity: dict[Link, int] = {
            c.link: c.max_link_capacity for c in data.connections}
        self.drones = {n: DroneState(self.start)
                       for n in range(1, data.nb_drones + 1)}
        self._moved: frozenset[int] = frozenset()
        self._shots: dict[int, DroneSnapshot] = {}

    def play(self, lines: list[str],
             after_turn: Callable[[Counter[Link]], None] | None = None,
             keep_states: bool = True) -> list[TurnState]:
        """Replay all lines; return the fleet before and after each turn.

        `after_turn` receives the links used during a turn and may raise
        ValueError. Raises ValueError ('turn N: ...') on any broken rule.
        With `keep_states` False nothing is recorded and [] is returned
        (enough to only check the output).
        """
        states = [self.snapshot()] if keep_states else []
        for turn, line in enumerate(lines, start=1):
            try:
                links = self._step(line)
                if after_turn is not None:
                    after_turn(links)
            except ValueError as error:
                raise ValueError(f"turn {turn}: {error}") from None
            if keep_states:
                states.append(self.snapshot())
        return states

    def snapshot(self) -> TurnState:
        """Freeze the current fleet.

        A drone that did not change since the last snapshot reuses the same
        DroneSnapshot object, so a long replay stores only the changes.
        """
        shots = self._shots
        fleet = []
        for number, drone in self.drones.items():
            zone = None if drone.flight else drone.zone
            shot = shots.get(number)
            if (shot is None or shot.zone != zone
                    or shot.flight != drone.flight):
                shot = shots[number] = DroneSnapshot(
                    number, zone, drone.flight)
            fleet.append(shot)
        delivered = sum(1 for d in self.drones.values()
                        if d.zone == self.end)
        return TurnState(tuple(fleet), self._moved, delivered)

    def _step(self, line: str) -> Counter[Link]:
        """Apply one line; return how many drones used each link."""
        if all(d.zone == self.end for d in self.drones.values()):
            raise ValueError("simulation continues after delivery")
        moves = self._parse(line)
        links: Counter[Link] = Counter()
        for number, drone in self.drones.items():
            token = moves.get(number)
            if drone.flight is not None:
                self._land(number, drone, token, links)
            elif token is None:
                continue
            elif drone.zone == self.end:
                raise ValueError(f"D{number} moves after delivery")
            elif "-" in token:
                self._take_off(number, drone, token, links)
            else:
                self._walk(number, drone, token, links)
        self._moved = frozenset(moves)
        return links

    def _parse(self, line: str) -> dict[int, str]:
        """Read 'D<id>-<destination>' tokens into {id: destination}."""
        moves: dict[int, str] = {}
        for token in line.split():
            match = MOVE.fullmatch(token)
            if match is None:
                raise ValueError(f"invalid movement '{token}'")
            number = int(match[1])
            if number not in self.drones:
                raise ValueError(f"unknown drone D{number}")
            if number in moves:
                raise ValueError(f"D{number} moves twice")
            moves[number] = match[2]
        return moves

    def _hop(self, number: int, source: str, target: str,
             links: Counter[Link]) -> str:
        """Check one hop, count its link and return the target zone type."""
        link = frozenset((source, target))
        if link not in self.capacity:
            raise ValueError(
                f"D{number} cannot go from '{source}' to '{target}'")
        if self.zones[target].zone_type == "blocked":
            raise ValueError(f"D{number} enters blocked zone '{target}'")
        links[link] += 1
        return self.zones[target].zone_type

    def _walk(self, number: int, drone: DroneState, target: str,
              links: Counter[Link]) -> None:
        """Ordinary move: one turn, never into a restricted zone."""
        if self._hop(number, drone.zone, target, links) == "restricted":
            raise ValueError(
                f"D{number} must use '{drone.zone}-{target}' "
                f"to enter restricted zone '{target}'")
        drone.zone = target

    def _take_off(self, number: int, drone: DroneState, token: str,
                  links: Counter[Link]) -> None:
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

    @staticmethod
    def _land(number: int, drone: DroneState, token: str | None,
              links: Counter[Link]) -> None:
        """Second turn of a flight: the drone must land, no waiting."""
        assert drone.flight is not None
        target = drone.flight[1]
        if token != target:
            raise ValueError(f"D{number} must land in '{target}'")
        links[frozenset(drone.flight)] += 1
        drone.zone, drone.flight = target, None


class OutputChecker:
    """Check a whole output: every move, every capacity, every delivery."""

    def __init__(self, data: MapData) -> None:
        """Start a replay of the map."""
        self._replay = Replay(data)

    def check(self, lines: list[str],
              keep_states: bool = False) -> list[TurnState]:
        """Replay all lines and return states when requested.

        Raises ValueError for an invalid output. With `keep_states` false,
        the replay does not retain turn snapshots and returns an empty list.
        """
        replay = self._replay
        states = replay.play(
            lines, self._check_capacities, keep_states=keep_states)
        for number, drone in replay.drones.items():
            if drone.zone != replay.end:
                raise ValueError(
                    f"after turn {len(lines)}: D{number} was not delivered")
        return states

    def _check_capacities(self, links: Counter[Link]) -> None:
        """Check zone and link capacities after a turn."""
        replay = self._replay
        in_zone = Counter(
            d.zone for d in replay.drones.values() if d.flight is None)
        for zone, count in in_zone.items():
            limit = replay.zones[zone].max_drones
            if zone not in (replay.start, replay.end) and count > limit:
                raise ValueError(
                    f"zone '{zone}' contains {count} drones, "
                    f"maximum is {limit}")
        for link, count in links.items():
            if count > replay.capacity[link]:
                raise ValueError(
                    f"link '{'-'.join(sorted(link))}' carries {count} "
                    f"drones, maximum is {replay.capacity[link]}")
