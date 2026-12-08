"""Smoke tests for the standalone backend in eval."""

from pathlib import Path
import tempfile
import unittest

from checker import OutputChecker
from map_parser import MapParser, ParseError
from models import MapData
from simulator import Simulator

MAPS_DIR = Path(__file__).resolve().parents[1] / "maps"


class EvalBackendTests(unittest.TestCase):
    """Verify local maps work through the copied backend."""

    @staticmethod
    def _parse_map(content: str) -> MapData:
        with tempfile.TemporaryDirectory() as directory:
            map_path = Path(directory) / "map.txt"
            map_path.write_text(content, encoding="utf-8")
            return MapParser().parse(str(map_path))

    def test_sample_map_simulates_and_passes_checker(self) -> None:
        map_path = MAPS_DIR / "02_simple_fork.txt"
        data: MapData = MapParser().parse(str(map_path))
        lines = Simulator(data).run()

        OutputChecker(data).check(lines)
        self.assertEqual(len(lines), 4)

    def test_endpoint_metadata_keeps_existing_behavior(self) -> None:
        data = self._parse_map(
            "nb_drones: 1\n"
            "start_hub: start 0 0 [color=green max_drones=2]\n"
            "end_hub: end 1 0 [color=red zone=priority]\n"
        )

        start = data.zones["start"]
        end = data.zones["end"]
        self.assertEqual(start.color, "green")
        self.assertEqual(start.max_drones, 1)
        self.assertEqual(end.color, "red")
        self.assertEqual(end.zone_type, "priority")

    def test_endpoint_hubs_cannot_be_blocked(self) -> None:
        with self.assertRaisesRegex(ParseError, "cannot be a blocked zone"):
            self._parse_map(
                "nb_drones: 1\n"
                "start_hub: start 0 0 [zone=blocked]\n"
                "end_hub: end 1 0\n"
            )

    def test_drone_limit_remains_200(self) -> None:
        content = (
            "nb_drones: 200\n"
            "start_hub: start 0 0\n"
            "end_hub: end 1 0\n"
        )
        self.assertEqual(self._parse_map(content).nb_drones, 200)

        with self.assertRaisesRegex(
                ParseError, "number of drones must not exceed 200"):
            self._parse_map(content.replace("200", "201", 1))

    def test_coordinates_are_signed_integers_without_new_bounds(self) -> None:
        for x, y in ((23, -2), (24, 0), (-1, 0), (0, 3), (0, -3)):
            with self.subTest(coordinates=(x, y)):
                data = self._parse_map(
                    "nb_drones: 1\n"
                    "start_hub: start 100 100\n"
                    f"hub: point {x} {y}\n"
                    "end_hub: end 101 100\n"
                )
                self.assertEqual(
                    (data.zones["point"].x, data.zones["point"].y), (x, y))


if __name__ == "__main__":
    unittest.main()
