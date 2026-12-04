"""Tests for cross-declaration validation in MapParser."""

from pathlib import Path
import tempfile
import unittest

from map_parser import MapParser
from parse_error import ParseError


class MapParserTests(unittest.TestCase):
    def parse_text(self, content: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.txt"
            path.write_text(content, encoding="utf-8")
            return MapParser().parse(str(path))

    def test_rejects_connection_to_zone_not_yet_declared(self):
        content = (
            "nb_drones: 1\n"
            "start_hub: A 0 0\n"
            "connection: A-B\n"
            "end_hub: B 1 0\n"
        )
        with self.assertRaisesRegex(ParseError, "unknown zone 'B'"):
            self.parse_text(content)

    def test_rejects_duplicate_connection_in_reverse_order(self):
        content = (
            "nb_drones: 1\n"
            "start_hub: A 0 0\n"
            "end_hub: B 1 0\n"
            "connection: A-B\n"
            "connection: B-A\n"
        )
        with self.assertRaisesRegex(ParseError, "duplicate connection"):
            self.parse_text(content)

    def test_rejects_duplicate_zone_name(self):
        content = (
            "nb_drones: 1\n"
            "start_hub: A 0 0\n"
            "hub: A 1 0\n"
            "end_hub: B 2 0\n"
        )
        with self.assertRaisesRegex(ParseError, "duplicate zone name 'A'"):
            self.parse_text(content)

    def test_rejects_duplicate_start_hub(self):
        content = (
            "nb_drones: 1\n"
            "start_hub: A 0 0\n"
            "start_hub: B 1 0\n"
            "end_hub: C 2 0\n"
        )
        with self.assertRaisesRegex(ParseError, "duplicate start_hub"):
            self.parse_text(content)

    def test_rejects_missing_end_hub(self):
        content = "nb_drones: 1\nstart_hub: A 0 0\n"
        with self.assertRaisesRegex(ValueError, "Missing 'end_hub'"):
            self.parse_text(content)

    def test_rejects_nb_drones_not_on_first_line(self):
        content = "start_hub: A 0 0\nnb_drones: 1\nend_hub: B 1 0\n"
        with self.assertRaisesRegex(ParseError, "first declaration"):
            self.parse_text(content)


if __name__ == "__main__":
    unittest.main()
