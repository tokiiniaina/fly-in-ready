"""Smoke tests for the standalone backend in eval."""

import unittest

from checker import OutputChecker
from map_data import MapData
from map import MapParser
from parse_error import ParseError
from parser_function_zone import ZoneParser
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

    def test_endpoint_zones_only_allow_color_metadata(self) -> None:
        parser = ZoneParser()
        for declaration, prefix, color in (
            ("start_hub: start 0 0 [color=green]", "start_hub", "green"),
            ("end_hub: end 1 0 [color=red]", "end_hub", "red"),
        ):
            with self.subTest(declaration=declaration):
                kind, zone = parser.parse(declaration, 4)
                self.assertEqual(kind, prefix)
                self.assertEqual(zone.color, color)

        for declaration in (
            "start_hub: start 0 0 [max_drones=2]",
            "end_hub: end 1 0 [zone=priority]",
        ):
            with self.subTest(declaration=declaration):
                with self.assertRaisesRegex(
                    ParseError, "Line 4: only color metadata is allowed"
                ):
                    parser.parse(declaration, 4)

    def test_coordinates_stay_within_challenger_bounds(self) -> None:
        parser = ZoneParser()
        _, zone = parser.parse("hub: edge 23 -2", 5)
        self.assertEqual((zone.x, zone.y), (23, -2))

        for declaration in (
            "hub: too_far_x 24 0",
            "hub: negative_x -1 0",
            "hub: too_high_y 0 3",
            "hub: too_low_y 0 -3",
        ):
            with self.subTest(declaration=declaration):
                with self.assertRaisesRegex(
                    ParseError, "Line 5: coordinates must be within"
                ):
                    parser.parse(declaration, 5)


if __name__ == "__main__":
    unittest.main()
