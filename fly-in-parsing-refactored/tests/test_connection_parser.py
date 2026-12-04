"""Tests for connection declarations and their capacities."""

import unittest

from connection_parser import ConnectionParser
from parse_error import ParseError


class ConnectionParserTests(unittest.TestCase):
    def setUp(self):
        self.parser = ConnectionParser()

    def test_parses_capacity(self):
        connection = self.parser.parse(
            "connection: A-B [max_link_capacity=4]", 2
        )
        self.assertEqual(connection.max_link_capacity, 4)

    def test_uses_default_capacity_when_metadata_is_absent(self):
        connection = self.parser.parse("connection: A-B", 2)
        self.assertEqual(connection.max_link_capacity, 1)

    def test_rejects_self_connection(self):
        with self.assertRaisesRegex(ParseError, "different zones"):
            self.parser.parse("connection: A-A", 2)

    def test_rejects_unknown_metadata(self):
        with self.assertRaisesRegex(ParseError, "unknown metadata"):
            self.parser.parse("connection: A-B [capacity=4]", 2)

    def test_rejects_duplicate_metadata(self):
        with self.assertRaisesRegex(ParseError, "duplicate metadata"):
            self.parser.parse(
                "connection: A-B [max_link_capacity=2 max_link_capacity=3]",
                2,
            )

    def test_rejects_non_positive_capacity(self):
        for value in ("0", "-1"):
            with self.subTest(value=value):
                with self.assertRaises(ParseError):
                    self.parser.parse(
                        f"connection: A-B [max_link_capacity={value}]", 2
                    )

    def test_rejects_non_integer_capacity(self):
        with self.assertRaisesRegex(ParseError, "positive integer"):
            self.parser.parse(
                "connection: A-B [max_link_capacity=abc]", 2
            )

    def test_rejects_malformed_metadata_block(self):
        with self.assertRaisesRegex(ParseError, "metadata block"):
            self.parser.parse("connection: A-B [max_link_capacity=2", 2)


if __name__ == "__main__":
    unittest.main()
