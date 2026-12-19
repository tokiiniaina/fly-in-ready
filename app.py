"""Command line of Fly-in, and the whole backend in one call."""

import argparse
import sys
from collections import Counter
from dataclasses import dataclass

from checker import OutputChecker, Replay, TurnState
from map_parser import MapParser
from models import MapData
from simulator import Simulator


@dataclass(frozen=True)
class Solution:
    """A solved map: the lines to print, the turns, and the checker verdict."""

    data: MapData
    lines: list[str]
    states: list[TurnState]
    check_error: str | None

    @property
    def valid(self) -> bool:
        """Tell whether the checker accepted the lines."""
        return self.check_error is None

    @property
    def total_turns(self) -> int:
        """Number of simulation turns (states[0] is the start)."""
        return len(self.states) - 1

    @classmethod
    def solve(cls, map_path: str, time_limit: float) -> "Solution":
        """Solve a map: used by the command line and by the viewer.

        Raises:
            OSError: If the map file cannot be read.
            ValueError: If the map is invalid or cannot be simulated.
        """
        # 1. Read the map.
        data = MapParser().parse(map_path)
        # 2. Find the moves of the drones.
        lines = Simulator(data, time_limit).run()
        # 3. Check them with the independent checker.
        try:
            states = OutputChecker(data).check(lines)
            error = None
        except ValueError as exc:
            # Rule broken: still replay the moves so the viewer can show them.
            states = Replay(data).play(lines)
            error = str(exc)
        # 4. Build the result.
        return cls(data, lines, states, error)


class CliApplication:
    """Parse the map, simulate, print the turns."""

    @staticmethod
    def _parser() -> argparse.ArgumentParser:
        """Create the argument parser."""
        parser = argparse.ArgumentParser(prog="fly_in.py")
        parser.add_argument("map", nargs="?", default=None,
                            help="path of the map file")
        parser.add_argument("--gui", action="store_true",
                            help="open the 2D graphical viewer")
        parser.add_argument("--details", "--capacity-info",
                            dest="capacity_info", action="store_true",
                            help="show detailed information for each turn")
        parser.add_argument("--timeout", type=float, default=30.0,
                            metavar="SECONDS",
                            help="abort if the simulation takes longer")
        return parser

    @staticmethod
    def _show_capacity_info(data: MapData, lines: list[str],
                            states: list[TurnState]) -> None:
        """Print detailed information after every turn."""
        start, end = data.hubs()

        for turn, state in enumerate(states[1:], start=1):
            prev = states[turn - 1]
            used: Counter[frozenset[str]] = Counter()
            for old, drone in zip(prev.drones, state.drones):
                if old.flight is not None:
                    edge = frozenset(old.flight)
                elif drone.flight is not None:
                    edge = frozenset(drone.flight)
                elif old.zone != drone.zone:
                    assert old.zone is not None and drone.zone is not None
                    edge = frozenset((old.zone, drone.zone))
                else:
                    continue
                used[edge] += 1

            print(f"\n--- Turn {turn} ---", file=sys.stderr)
            print(f"Moves: {lines[turn - 1]}", file=sys.stderr)
            print(f"Delivered: {state.delivered}/{data.nb_drones}",
                  file=sys.stderr)

            print("Drones:", file=sys.stderr)
            for drone in state.drones:
                if drone.flight is not None:
                    position = f"flying {drone.flight[0]} -> {drone.flight[1]}"
                elif drone.zone == end:
                    position = f"arrived at {end}"
                else:
                    position = f"zone {drone.zone}"

                print(f"  D{drone.drone_id}: {position}", file=sys.stderr)

            zones = Counter(
                drone.zone for drone in state.drones
                if drone.zone is not None)

            print("Zones:", file=sys.stderr)
            for name, zone in data.zones.items():
                limit = (
                    "unlimited" if name in (start, end) else zone.max_drones
                )
                print(f"  {name}: {zones[name]}/{limit}", file=sys.stderr)

            print("Connections:", file=sys.stderr)
            for connection in data.connections:
                count = used[connection.link]
                print(
                    f"  {connection.zone1}-{connection.zone2}: "
                    f"{count}/{connection.max_link_capacity}",
                    file=sys.stderr
                )

    @staticmethod
    def _show_gui(map_path: str | None) -> int:
        """Open the 2D viewer and return the exit code."""
        try:
            from viewer_app import ViewerApp
            return ViewerApp(map_path).run()
        except ImportError as error:
            print(f"Error: cannot start the viewer: {error} "
                  "(run 'make install')", file=sys.stderr)
            return 1
        except (OSError, ValueError) as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1

    def run(self, argv: list[str] | None = None) -> int:
        """Run the program and return the exit code."""
        parser = self._parser()
        args = parser.parse_args(argv)
        if args.timeout <= 0:
            parser.error("--timeout must be positive")
        if args.map is None or args.gui:
            return self._show_gui(args.map)
        try:
            solution = Solution.solve(args.map, args.timeout)
        except OSError as error:
            print(f"Error: cannot read '{error.filename}'", file=sys.stderr)
            return 1
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        if solution.check_error is not None:
            print(f"Error: {solution.check_error}", file=sys.stderr)
            return 1
        print("\n".join(solution.lines))
        if args.capacity_info:
            self._show_capacity_info(
                solution.data, solution.lines, solution.states)
        print(f"{len(solution.lines)} turns", file=sys.stderr)
        return 0