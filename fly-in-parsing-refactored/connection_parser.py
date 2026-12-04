"""Parse connection declarations."""

import re

from connection import Connection
from metadata_parser import MetadataParser
from parse_error import ParseError


class ConnectionParser:
    """Parse 'connection: <zone1>-<zone2> [max_link_capacity=N]'."""

    PATTERN = re.compile(r"connection:\s*([^\s\-]+)-([^\s\-]+)(?:\s+(.*))?")

    def __init__(self) -> None:
        self._metadata = MetadataParser()

    def parse(self, line: str, line_number: int) -> Connection:
        """Parse a connection declaration and return its data."""
        match = self.PATTERN.fullmatch(line)
        if match is None:
            raise ParseError(line_number, "invalid connection declaration")

        zone1, zone2, block = match.groups()
        if zone1 == zone2:
            raise ParseError(
                line_number, "a connection must link two different zones")

        capacity = 1
        if block is not None:
            capacity = self._read_capacity(block, line_number)
        return Connection(zone1, zone2, capacity)

    def _read_capacity(self, block: str, line_number: int) -> int:
        """Read and validate max_link_capacity from a metadata block."""
        metadata = self._metadata.parse(
            block, {"max_link_capacity"}, line_number
        )
        value = metadata["max_link_capacity"]
        if not value.isascii() or not value.isdigit():
            raise ParseError(
                line_number, "max_link_capacity must be a positive integer")

        capacity = int(value)
        if capacity <= 0:
            raise ParseError(
                line_number, "max_link_capacity must be positive")
        return capacity
