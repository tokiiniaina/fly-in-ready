"""Tests for malformed zone declarations."""

from pathlib import Path
import tempfile
import unittest

from map_parser import MapParser
from parse_error import ParseError


class MapParserValidationTests(unittest.TestCase):
    def test_missing_zone_coordinate_reports_missing_coordinate(self) -> None:
        content = (
            "nb_drones: 1\n"
            "start_hub: start 0 0\n"
            "hub: waypoint 1 [color=blue]\n"
            "end_hub: goal 3 0\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            map_path = Path(directory) / "map.txt"
            map_path.write_text(content, encoding="utf-8")
            with self.assertRaisesRegex(
                ParseError,
                "Line 3: expected a name and two coordinates",
            ):
                MapParser().parse(str(map_path))


if __name__ == "__main__":
    unittest.main()
