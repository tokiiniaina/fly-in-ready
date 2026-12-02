"""Parse zone declarations."""

import re

from parse_error import ParseError
from src_zone import Zone


class ZoneParser:
    """Parse 'hub', 'start_hub' and 'end_hub' declarations."""

    PREFIXES = ("hub", "start_hub", "end_hub")
    ZONE_TYPES = ("normal", "blocked", "restricted", "priority")
    METADATA_KEYS = ("zone", "color", "max_drones")
    # Bounds match the extents of maps/01_the_impossible_dream.txt.
    MIN_X, MAX_X = 0, 23
    MIN_Y, MAX_Y = -2, 2

    def parse(self, line: str, line_number: int) -> tuple[str, Zone]:
        """Parse a zone declaration and return its kind and data."""
        if ":" not in line:
            raise ParseError(line_number, "invalid zone declaration")
        prefix, content = line.split(":", 1)
        content = content.replace("[", " [", 1)
        prefix = prefix.strip()
        if prefix not in self.PREFIXES:
            raise ParseError(
                line_number, f"unknown zone declaration '{prefix}'")
        parts = content.split()

        if len(parts) < 3:
            raise ParseError(
                line_number, "expected a name and two coordinates")
        if "-" in parts[0]:
            raise ParseError(line_number, "zone names cannot contain dashes")

        x, y = self._read_coordinates(parts[1:3], line_number)
        metadata = self._read_metadata(parts[3:], line_number)
        if prefix != "hub" and any(key != "color" for key in metadata):
            raise ParseError(
                line_number,
                f"only color metadata is allowed on '{prefix}'",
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
            max_drones=self._read_max_drones(metadata, line_number),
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
        x, y = int(values[0]), int(values[1])
        if not (
            self.MIN_X <= x <= self.MAX_X
            and self.MIN_Y <= y <= self.MAX_Y
        ):
            raise ParseError(
                line_number,
                f"coordinates must be within "
                f"x={self.MIN_X}..{self.MAX_X} and "
                f"y={self.MIN_Y}..{self.MAX_Y}",
            )
        return x, y

    def _read_metadata(
        self,
        tokens: list[str],
        line_number: int,
    ) -> dict[str, str]:
        """Read the optional '[key=value ...]' block of a zone."""
        if not tokens:
            return {}

        text = " ".join(tokens)
        if not (text.startswith("[") and text.endswith("]")):
            raise ParseError(line_number, "invalid metadata block")

        text = text[1:-1].strip()
        if not text:
            raise ParseError(line_number, "metadata block cannot be empty")

        text = re.sub(r"\s*=\*", "=", text)

        metadata: dict[str, str] = {}
        for item in text.split():
            if not re.fullmatch(r"[a-z_]+=[^\s=\[\]]+", item):
                raise ParseError(
                    line_number, f"invalid metadata item '{item}'")

            key, value = item.split("=", 1)
            if key not in self.METADATA_KEYS:
                raise ParseError(
                    line_number, f"unknown zone metadata '{key}'")
            if key in metadata:
                raise ParseError(
                    line_number, f"duplicate metadata '{key}'")
            metadata[key] = value

        return metadata

    def _read_max_drones(
        self,
        metadata: dict[str, str],
        line_number: int,
    ) -> int:
        """Read max_drones, defaulting to one."""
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
