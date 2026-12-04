"""Tests for the shared metadata-block parser."""

import unittest

from metadata_parser import MetadataParser
from parse_error import ParseError


class MetadataParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = MetadataParser()
        self.allowed_keys = {"zone", "color", "max_drones"}

    def test_parses_multiple_metadata_items(self):
        result = self.parser.parse(
            "[zone=priority color=blue max_drones=2]",
            self.allowed_keys,
            7,
        )
        self.assertEqual(
            result,
            {"zone": "priority", "color": "blue", "max_drones": "2"},
        )

    def test_rejects_missing_opening_bracket(self):
        with self.assertRaises(ParseError):
            self.parser.parse("color=blue]", self.allowed_keys, 3)

    def test_rejects_missing_closing_bracket(self):
        with self.assertRaises(ParseError):
            self.parser.parse("[color=blue", self.allowed_keys, 3)

    def test_rejects_empty_block(self):
        with self.assertRaises(ParseError):
            self.parser.parse("[   ]", self.allowed_keys, 3)

    def test_rejects_item_without_equals(self):
        with self.assertRaises(ParseError):
            self.parser.parse("[color]", self.allowed_keys, 3)

    def test_rejects_empty_value(self):
        with self.assertRaises(ParseError):
            self.parser.parse("[color=]", self.allowed_keys, 3)

    def test_rejects_spaces_around_equals(self):
        with self.assertRaises(ParseError):
            self.parser.parse("[color =blue]", self.allowed_keys, 3)
        with self.assertRaises(ParseError):
            self.parser.parse("[color= blue]", self.allowed_keys, 3)

    def test_rejects_duplicate_key(self):
        with self.assertRaises(ParseError):
            self.parser.parse(
                "[color=blue color=red]", self.allowed_keys, 3
            )

    def test_rejects_unknown_key(self):
        with self.assertRaises(ParseError):
            self.parser.parse("[unknown=value]", self.allowed_keys, 3)

    def test_preserves_line_number_in_error(self):
        with self.assertRaisesRegex(ParseError, r"Line 12:") as context:
            self.parser.parse("[color=]", self.allowed_keys, 12)
        self.assertEqual(context.exception.line_number, 12)
        self.assertEqual(context.exception.cause, "invalid metadata item 'color='")


if __name__ == "__main__":
    unittest.main()
