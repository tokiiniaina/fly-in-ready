"""Smoke tests for the standalone backend in eval."""

import unittest

from checker import OutputChecker
from map_data import MapData
from parser_function_init import MapParser
from simulator import Simulator
from viewer_paths import MAPS_DIR


class EvalBackendTests(unittest.TestCase):
    """Verify local maps work through the copied backend."""

    def test_sample_map_simulates_and_passes_checker(self) -> None:
        map_path = MAPS_DIR / "02_simple_fork.txt"
        data: MapData = MapParser().parse(str(map_path))
        lines = Simulator(data).run()

        OutputChecker(data).check(lines)
        self.assertEqual(len(lines), 4)


if __name__ == "__main__":
    unittest.main()
