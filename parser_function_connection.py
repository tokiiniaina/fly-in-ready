"""Parse connection declarations."""

import re

from src_connection import Connection


class ConnectionParser:
    """Parse 'connection: <zone1>-<zone2> [max_link_capacity=N]'."""

    PATTERN = re.compile(r"connection:\s*([^\s\-]+)-([^\s\-]+)(?:\s+(.*))?")

    def parse(self, line: str, line_number: int) -> Connection:
        """Parse a connection declaration and return its data."""
        match = self.PATTERN.fullmatch(line.strip())

        if match is None:
            raise ValueError(
                f"Line {line_number}: invalid connection declaration"
            )

        zone1, zone2, metadata_block = match.groups()

        if zone1 == zone2:
            raise ValueError(
                f"Line {line_number}: a connection must link two "
                "different zones"
            )

        capacity = 1
        if metadata_block is not None:
            capacity = self._read_capacity(metadata_block, line_number)

        return Connection(
            zone1=zone1,
            zone2=zone2,
            max_link_capacity=capacity,
        )

    def _read_capacity(self, block: str, line_number: int) -> int:
        """Read max_link_capacity from a '[...]' metadata block."""
        if not (block.startswith("[") and block.endswith("]")):
            raise ValueError(
                f"Line {line_number}: invalid metadata block"
            )

        text = block[1:-1].strip()

        keys = re.findall(r"([a-z_]+)\s*=", text)
        if len(keys) != len(set(keys)):
            raise ValueError(
                f"Line {line_number}: duplicate connection metadata"
            )

        unknown = [key for key in keys if key != "max_link_capacity"]
        if unknown:
            raise ValueError(
                f"Line {line_number}: unknown connection metadata "
                f"'{unknown[0]}'"
            )

        match = re.fullmatch(r"max_link_capacity\s*=\s*([^\s=\[\]]+)", text)
        if match is None:
            raise ValueError(
                f"Line {line_number}: invalid connection metadata"
            )

        value = match.group(1)
        if not value.isascii() or not value.isdigit():
            raise ValueError(
                f"Line {line_number}: max_link_capacity must be "
                "a positive integer"
            )

        capacity = int(value)
        if capacity <= 0:
            raise ValueError(
                f"Line {line_number}: max_link_capacity must be "
                "positive"
            )
        return capacity
