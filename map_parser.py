"""Parse a map file into a MapData."""

import re
from pathlib import Path

from models import Connection, Link, MapData, Zone


class ParseError(ValueError):
    """Parsing error that reports its line number."""

    def __init__(self, line_number: int, cause: str) -> None:
        """Build the message and keep the details."""
        self.line_number = line_number
        self.cause = cause
        super().__init__(f"Line {line_number}: {cause}")


class MapParser:
    """Read declarations one by one, checking each against the map so far.

    Flow: read lines -> check 'nb_drones' comes first -> read every
    declaration (drones, zones, connections) -> check start and end exist.
    """

    MAX_DRONES = 1000
    MAX_VALUE = 10 ** 9
    ZONE_PREFIXES = ("hub", "start_hub", "end_hub")
    ZONE_TYPES = ("normal", "blocked", "restricted", "priority")
    ZONE_METADATA = {"zone", "color", "max_drones"}
    CONNECTION_PATTERN = re.compile(
        r"connection:\s*([^\s\-]+)-([^\s\-]+)(?:\s+(.*))?")
    METADATA_ITEM = re.compile(r"[a-z_]+=[^\s=\[\]]+")

    def __init__(self) -> None:
        """Start with an empty map, at no line."""
        self._data = MapData()
        self._links: set[Link] = set()
        self._line = 0

    def parse(self, file_path: str) -> MapData:
        """Parse the drone count, zones and connections of a map file."""
        lines = self._read_lines(file_path)
        self._check_first_line(lines)
        self._data = MapData()
        self._links = set()
        for number, text in lines:
            self._line = number
            self._read_line(text)
        if self._data.start_hub is None:
            raise ValueError("Missing 'start_hub' declaration")
        if self._data.end_hub is None:
            raise ValueError("Missing 'end_hub' declaration")
        return self._data

    def _error(self, cause: str) -> ParseError:
        """Build an error for the line being read."""
        return ParseError(self._line, cause)

    def _positive_int(
        self, value: str, name: str, maximum: int = MAX_VALUE,
    ) -> int:
        """Convert a text to a positive integer or raise ParseError."""
        digits = value.lstrip("0")
        if not (value.isascii() and value.isdigit()) or not digits:
            raise self._error(f"{name} must be a positive integer")
        if len(digits) > len(str(maximum)) or int(digits) > maximum:
            raise self._error(f"{name} must not exceed {maximum}")
        return int(digits)

    def _coordinate(self, text: str) -> int:
        """Parse a signed coordinate within the supported range."""
        match = re.fullmatch(r"([+-]?)([0-9]+)", text)
        if match is None:
            raise self._error("coordinates must be integers")
        digits = match[2].lstrip("0") or "0"
        if (len(digits) > len(str(self.MAX_VALUE))
                or int(digits) > self.MAX_VALUE):
            raise self._error(
                "coordinates must be between "
                f"-{self.MAX_VALUE} and {self.MAX_VALUE}")
        return -int(digits) if match[1] == "-" else int(digits)

    @staticmethod
    def _read_lines(file_path: str) -> list[tuple[int, str]]:
        """Read non-empty, comment-free lines with their line numbers."""
        lines: list[tuple[int, str]] = []
        with Path(file_path).open("r", encoding="utf-8") as file:
            for number, raw in enumerate(file, start=1):
                text = raw.split("#", 1)[0].strip()
                if text:
                    lines.append((number, text))
        return lines

    def _check_first_line(self, lines: list[tuple[int, str]]) -> None:
        """Check that 'nb_drones' is the first declaration."""
        if not lines:
            raise ValueError("Empty map file")
        number, first = lines[0]
        if self._is_drone_line(first):
            return
        if not any(self._is_drone_line(text) for _, text in lines):
            raise ValueError("Missing 'nb_drones' declaration")
        raise ParseError(number, "'nb_drones' must be the first declaration")

    def _read_line(self, line: str) -> None:
        """Send one line to the reader of its declaration."""
        keyword = line.split(":", 1)[0].strip()
        if self._is_drone_line(line):
            self._read_drone_count(line)
        elif keyword in self.ZONE_PREFIXES:
            self._add_zone(line)
        elif keyword == "connection":
            self._add_connection(line)
        else:
            first_word = line.split()[0]
            if first_word in (*self.ZONE_PREFIXES, "connection"):
                raise self._error(f"missing ':' after '{first_word}'")
            raise self._error(f"unknown declaration '{line}'")

    @staticmethod
    def _is_drone_line(line: str) -> bool:
        """Recognize the 'nb_drones' key, with optional spaces before ':'."""
        return ":" in line and line.split(":", 1)[0].strip() == "nb_drones"

    def _read_drone_count(self, line: str) -> None:
        """Read 'nb_drones: <positive integer up to 200>'."""
        if self._data.nb_drones:
            raise self._error("duplicate nb_drones declaration")
        count = self._positive_int(
            line.split(":", 1)[1].strip(), "number of drones",
            self.MAX_DRONES)
        self._data.nb_drones = count

    def _add_zone(self, line: str) -> None:
        """Read a zone line and register it (and the start/end marker)."""
        kind, zone = self._read_zone(line)
        if zone.name in self._data.zones:
            raise self._error(f"duplicate zone name '{zone.name}'")
        for other in self._data.zones.values():
            if (other.x, other.y) == (zone.x, zone.y):
                raise self._error(
                    f"zone '{zone.name}' overlaps with zone '{other.name}'")
        self._data.zones[zone.name] = zone
        if kind != "hub":
            if getattr(self._data, kind) is not None:
                raise self._error(f"duplicate {kind} declaration")
            setattr(self._data, kind, zone.name)

    def _read_zone(self, line: str) -> tuple[str, Zone]:
        """Parse a zone declaration and return its prefix and data.

        On start_hub and end_hub, max_drones is accepted but ignored.
        """
        if ":" not in line:
            raise self._error("invalid zone declaration")
        prefix, content = line.split(":", 1)
        prefix = prefix.strip()
        parts = content.replace("[", " [", 1).split()
        zone_parts = content.split("[", 1)[0].split()
        if len(zone_parts) < 3:
            raise self._error("expected a name and two coordinates")
        if "-" in parts[0]:
            raise self._error("zone names cannot contain dashes")
        x, y = (
            self._coordinate(zone_parts[1]),
            self._coordinate(zone_parts[2]),
        )

        metadata: dict[str, str] = {}
        if parts[3:]:
            metadata = self._read_metadata(
                " ".join(parts[3:]), self.ZONE_METADATA)
        zone_type = metadata.get("zone", "normal")
        if zone_type not in self.ZONE_TYPES:
            raise self._error(f"invalid zone type '{zone_type}'")
        if prefix != "hub" and zone_type == "blocked":
            raise self._error(f"'{prefix}' cannot be a blocked zone")
        max_drones = 1
        if prefix == "hub" and "max_drones" in metadata:
            max_drones = self._positive_int(
                metadata["max_drones"], "max_drones")
        zone = Zone(zone_parts[0], x, y, zone_type,
                    metadata.get("color", "none"), max_drones)
        return prefix, zone

    def _add_connection(self, line: str) -> None:
        """Read a connection line and register it."""
        connection = self._read_connection(line)
        for name in (connection.zone1, connection.zone2):
            if name not in self._data.zones:
                raise self._error(f"unknown zone '{name}'")
        if connection.link in self._links:
            raise self._error(
                "duplicate connection "
                f"'{connection.zone1}-{connection.zone2}'")
        self._links.add(connection.link)
        self._data.connections.append(connection)

    def _read_connection(self, line: str) -> Connection:
        """Parse 'connection: <zone1>-<zone2> [max_link_capacity=N]'."""
        match = self.CONNECTION_PATTERN.fullmatch(line)
        if match is None:
            raise self._error("invalid connection declaration")
        zone1, zone2, block = match.groups()
        if zone1 == zone2:
            raise self._error("a connection must link two different zones")
        capacity = 1
        if block is not None:
            metadata = self._read_metadata(block, {"max_link_capacity"})
            capacity = self._positive_int(
                metadata["max_link_capacity"], "max_link_capacity")
        return Connection(zone1, zone2, capacity)

    def _read_metadata(self, block: str, allowed: set[str]
                       ) -> dict[str, str]:
        """Read a '[key=value ...]' block into a dict."""
        if not (block.startswith("[") and block.endswith("]")):
            raise self._error("invalid metadata block")
        text = block[1:-1].strip()
        if not text:
            raise self._error("metadata block cannot be empty")
        metadata: dict[str, str] = {}
        for item in text.split():
            if self.METADATA_ITEM.fullmatch(item) is None:
                raise self._error(f"invalid metadata item '{item}'")
            key, value = item.split("=", 1)
            if key in metadata:
                raise self._error(f"duplicate metadata '{key}'")
            if key not in allowed:
                raise self._error(f"unknown metadata '{key}'")
            metadata[key] = value
        return metadata
