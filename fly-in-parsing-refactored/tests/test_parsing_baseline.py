"""Baseline tests for the parser project as provided in fly-in-parsing.zip."""

from pathlib import Path
import tempfile
import unittest

from connection_parser import ConnectionParser
from drone_count_parser import DroneCountParser
from line_reader import LineReader
from map_data import MapData
from map_parser import MapParser
from zone_parser import ZoneParser


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAPS_DIR = PROJECT_ROOT / "maps"


class LineReaderBaselineTests(unittest.TestCase):
    def test_removes_comments_and_blank_lines_and_keeps_physical_line_numbers(self):
        content = "# comment\n\nnb_drones: 2 # inline comment\n  hub: A 0 0  \n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.txt"
            path.write_text(content, encoding="utf-8")

            result = LineReader().read(str(path))

        self.assertEqual(result, [(3, "nb_drones: 2"), (4, "hub: A 0 0")])


class SpecializedParserBaselineTests(unittest.TestCase):
    def test_drone_count_parser_accepts_positive_integer(self):
        parser = DroneCountParser()
        self.assertTrue(parser.is_declaration("nb_drones: 4"))
        self.assertEqual(parser.parse("nb_drones: 4", 1), 4)

    def test_zone_parser_parses_basic_zone(self):
        kind, zone = ZoneParser().parse("hub: A 2 -1", 1)
        self.assertEqual(kind, "hub")
        self.assertEqual((zone.name, zone.x, zone.y), ("A", 2, -1))
        self.assertEqual(zone.zone_type, "normal")
        self.assertEqual(zone.max_drones, 1)

    def test_zone_parser_accepts_integer_coordinates_outside_example_map_bounds(self):
        _, zone = ZoneParser().parse("hub: A 1000 -1000", 1)
        self.assertEqual((zone.x, zone.y), (1000, -1000))

    def test_zone_parser_accepts_metadata_attached_to_last_coordinate(self):
        _, zone = ZoneParser().parse("hub: A 2 -1[color=blue]", 1)
        self.assertEqual(zone.color, "blue")

    def test_drone_count_parser_has_no_arbitrary_maximum_of_100(self):
        self.assertEqual(DroneCountParser().parse("nb_drones: 101", 1), 101)

    def test_connection_parser_uses_default_capacity(self):
        connection = ConnectionParser().parse("connection: A-B", 1)
        self.assertEqual((connection.zone1, connection.zone2), ("A", "B"))
        self.assertEqual(connection.max_link_capacity, 1)

    def test_start_and_end_ignore_max_drones_value(self):
        parser = ZoneParser()
        for declaration in ("start_hub", "end_hub"):
            with self.subTest(declaration=declaration):
                kind, zone = parser.parse(
                    f"{declaration}: A 1 0 [max_drones=not_a_number]", 4
                )
                self.assertEqual(kind, declaration)
                self.assertEqual(zone.max_drones, 1)

    def test_regular_hub_validates_max_drones(self):
        with self.assertRaisesRegex(ValueError, "max_drones"):
            ZoneParser().parse("hub: A 1 0 [max_drones=not_a_number]", 4)


class ExampleMapsBaselineTests(unittest.TestCase):
    def test_all_supplied_example_maps_parse(self):
        parser = MapParser()
        map_paths = sorted(MAPS_DIR.glob("*.txt"))
        self.assertEqual(len(map_paths), 11, "Unexpected number of example maps")

        for path in map_paths:
            with self.subTest(map_file=path.name):
                data = parser.parse(str(path))
                self.assertGreater(data.nb_drones, 0)
                self.assertIsNotNone(data.start_hub)
                self.assertIsNotNone(data.end_hub)
                self.assertIn(data.start_hub, data.zones)
                self.assertIn(data.end_hub, data.zones)

    def test_map_data_uses_none_for_unparsed_drone_count(self):
        self.assertIsNone(MapData().nb_drones)

    def test_map_parser_allows_distinct_zones_at_same_coordinates(self):
        content = (
            "nb_drones: 1\n"
            "start_hub: A 0 0\n"
            "end_hub: B 0 0\n"
            "connection: A-B\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.txt"
            path.write_text(content, encoding="utf-8")
            data = MapParser().parse(str(path))

        self.assertEqual(set(data.zones), {"A", "B"})
        self.assertEqual((data.zones["A"].x, data.zones["A"].y), (0, 0))
        self.assertEqual((data.zones["B"].x, data.zones["B"].y), (0, 0))


if __name__ == "__main__":
    unittest.main()
