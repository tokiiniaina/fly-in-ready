"""Command line of Fly-in, and the whole backend in one call."""

import argparse
import sys
from dataclasses import dataclass

from checker import OutputChecker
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
    def solve(cls, map_path: str) -> "Solution":
        """Parse, simulate and check; the checker verdict is stored.

        Raises:
            OSError: If the map file cannot be read.
            ValueError: If the map is invalid or cannot be simulated.
        """
        data = MapParser().parse(map_path)
        lines = Simulator(data).run()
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
        return parser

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
        args = self._parser().parse_args(argv)
        if args.map is None:
            return self._show_gui(None)
        try:
            solution = Solution.solve(args.map)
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
        print(f"{len(solution.lines)} turns", file=sys.stderr)
        if args.gui:
            return self._show_gui(args.map)
        return 0
