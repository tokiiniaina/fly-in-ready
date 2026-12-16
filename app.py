"""Command line of Fly-in, and the whole backend in one call."""

import argparse
import sys
from collections import Counter
from dataclasses import dataclass

from checker import OutputChecker, Replay
from map_parser import MapParser
from models import MapData
from simulator import Simulator


@dataclass(frozen=True)
class Solution:
    """A solved map: the lines to print and the verdict of the checker."""

    data: MapData
    lines: list[str]
    check_error: str | None

    @property
    def valid(self) -> bool:
        """Tell whether the checker accepted the lines."""
        return self.check_error is None

    @classmethod
    def solve(cls, map_path: str,
              time_limit: float | None = None) -> "Solution":
        """Parse, simulate and check; the checker verdict is stored.

        Raises:
            OSError: If the map file cannot be read.
            ValueError: If the map is invalid or cannot be simulated.
        """
        data = MapParser().parse(map_path)
        lines = Simulator(data, time_limit).run()
        try:
            OutputChecker(data).check(lines)
        except ValueError as error:
            return cls(data, lines, str(error))
        return cls(data, lines, None)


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
    def _show_capacity_info(data: MapData, lines: list[str]) -> None:
        """Print detailed information after every turn."""
        usage = []
        states = Replay(data).play(
            lines, lambda links: usage.append(links.copy()))

        start, end = data.hubs()

        for turn, state in enumerate(states[1:], start=1):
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
                used = usage[turn - 1][connection.link]
                print(
                    f"  {connection.zone1}-{connection.zone2}: "
                    f"{used}/{connection.max_link_capacity}",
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
            self._show_capacity_info(solution.data, solution.lines)
        print(f"{len(solution.lines)} turns", file=sys.stderr)
        return 0
