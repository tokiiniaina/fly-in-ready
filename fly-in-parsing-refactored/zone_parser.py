"""Parse zone declarations."""

import re

from metadata_parser import MetadataParser
from parse_error import ParseError
from zone import Zone


class ZoneParser:
    """Parse 'hub', 'start_hub' and 'end_hub' declarations."""

    PREFIXES = ("hub", "start_hub", "end_hub")
    ZONE_TYPES = ("normal", "blocked", "restricted", "priority")
    METADATA_KEYS = ("zone", "color", "max_drones")

    def __init__(self) -> None:
        self._metadata = MetadataParser()

    def parse(self, line: str, line_number: int) -> tuple[str, Zone]:
        """Parse a zone declaration and return its kind and data."""
        if ":" not in line:
            raise ParseError(line_number, "invalid zone declaration")
        prefix, content = line.split(":", 1)
        prefix = prefix.strip()
        if prefix not in self.PREFIXES:
            raise ParseError(
                line_number, f"unknown zone declaration '{prefix}'")
        zone_content, has_metadata, metadata_content = content.partition("[")
        parts = zone_content.split()

        if len(parts) < 3:
            raise ParseError(
                line_number, "expected a name and two coordinates")
        if len(parts) > 3:
            raise ParseError(
                line_number, "unexpected content after zone coordinates")
        if "-" in parts[0]:
            raise ParseError(line_number, "zone names cannot contain dashes")

        x, y = self._read_coordinates(parts[1:3], line_number)
        metadata: dict[str, str] = {}
        if has_metadata:
            block = "[" + metadata_content
            metadata = self._metadata.parse(
                block, set(self.METADATA_KEYS), line_number
            )

        if prefix != "hub" and "zone" in metadata:
            raise ParseError(
                line_number,
                f"zone metadata is not allowed on '{prefix}'",
            )

        zone_type = metadata.get("zone", "normal")
        if zone_type not in self.ZONE_TYPES:
            raise ParseError(line_number, f"invalid zone type '{zone_type}'")

        zone = Zone(
            name=parts[0],
            x=x,
            y=y,
            zone_type=zone_type,
            color=metadata.get("color", "none"),
            max_drones=self._read_max_drones(metadata, prefix, line_number),
        )
        return prefix, zone

    def _read_coordinates(
        self,
        values: list[str],
        line_number: int,
    ) -> tuple[int, int]:
        """Read the two integer coordinates of a zone."""
        if any(re.fullmatch(r"[+-]?[0-9]+", v) is None for v in values):
            raise ParseError(line_number, "coordinates must be integers")
        return int(values[0]), int(values[1])

    def _read_max_drones(
        self,
        metadata: dict[str, str],
        prefix: str,
        line_number: int,
    ) -> int:
        """Read max_drones for regular hubs; start and end are unlimited."""
        if prefix in ("start_hub", "end_hub"):
            return 1
        if "max_drones" not in metadata:
            return 1

        value = metadata["max_drones"]
        if not value.isascii() or not value.isdigit():
            raise ParseError(
                line_number, "max_drones must be a positive integer")

        capacity = int(value)
        if capacity <= 0:
            raise ParseError(line_number, "max_drones must be positive")
        return capacity
