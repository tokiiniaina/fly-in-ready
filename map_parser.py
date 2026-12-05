"""Parse complete map files."""

import re
from pathlib import Path

from connection import Connection
from graph import Graph, LinkKey
from map_data import MapData
from parse_error import ParseError, positive_int
from zone import Zone


class MapParser:
    """Parse a map file into a MapData object."""

    MAX_DRONES = 100
    ZONE_PREFIXES = ("hub", "start_hub", "end_hub")
    ZONE_TYPES = ("normal", "blocked", "restricted", "priority")
    ZONE_METADATA = {"zone", "color", "max_drones"}
    MIN_X, MAX_X = 0, 23
    MIN_Y, MAX_Y = -2, 2
    CONNECTION_PATTERN = re.compile(
        r"connection:\s*([^\s\-]+)-([^\s\-]+)(?:\s+(.*))?")
    METADATA_ITEM = re.compile(r"[a-z_]+=[^\s=\[\]]+")

    # ---------- Entry point ----------

    def parse(self, file_path: str) -> MapData:
        """Parse the drone count, zones and connections in a map file."""
        lines = self._read_lines(file_path)
        self._check_first_line(lines)

        data = MapData()
        seen: set[LinkKey] = set()

        for line_number, line in lines:
            self._read_line(data, seen, line_number, line)

        self._check_complete(data)
        return data

    def _read_lines(self, file_path: str) -> list[tuple[int, str]]:
        """Read non-empty, comment-free lines with their line numbers."""
        lines: list[tuple[int, str]] = []
        with Path(file_path).open("r", encoding="utf-8") as file:
            for line_number, raw in enumerate(file, start=1):
                line = raw.split("#", 1)[0].strip()
                if line:
                    lines.append((line_number, line))
        return lines

    def _check_first_line(self, lines: list[tuple[int, str]]) -> None:
        """Check that 'nb_drones' is the first declaration."""
        if not lines:
            raise ValueError("Empty map file")

        first_number, first_line = lines[0]
        if self._is_drone_line(first_line):
            return

        if not any(self._is_drone_line(line) for _, line in lines):
            raise ValueError("Missing 'nb_drones' declaration")
        raise ParseError(
            first_number, "'nb_drones' must be the first declaration")

    def _read_line(
        self,
        data: MapData,
        seen: set[LinkKey],
        line_number: int,
        line: str,
    ) -> None:
        """Send one line to the right reader and store the result."""
        keyword = line.split(":", 1)[0].strip()

        if self._is_drone_line(line):
            if data.nb_drones:
                raise ParseError(
                    line_number, "duplicate nb_drones declaration")
            data.nb_drones = self._read_drone_count(line, line_number)

        elif keyword in self.ZONE_PREFIXES:
            self._add_zone(data, line, line_number)

        elif keyword == "connection":
            self._add_connection(data, seen, line, line_number)

        else:
            raise ParseError(
                line_number, f"unknown declaration '{line}'")

    def _check_complete(self, data: MapData) -> None:
        """Check that the map has a start and an end zone."""
        if data.start_hub is None:
            raise ValueError("Missing 'start_hub' declaration")
        if data.end_hub is None:
            raise ValueError("Missing 'end_hub' declaration")

    # ---------- Drone count ----------

    def _is_drone_line(self, line: str) -> bool:
        """Recognize the 'nb_drones' key, with optional spaces before ':'."""
        return ":" in line and line.split(":", 1)[0].strip() == "nb_drones"

    def _read_drone_count(self, line: str, line_number: int) -> int:
        """Parse 'nb_drones: <positive integer up to 100>'."""
        value = line.split(":", 1)[1].strip()
        nb_drones = positive_int(value, "number of drones", line_number)
        if nb_drones > self.MAX_DRONES:
            raise ParseError(
                line_number,
                f"number of drones must not exceed {self.MAX_DRONES}",
            )
        return nb_drones

    # ---------- Zones ----------

    def _add_zone(self, data: MapData, line: str, line_number: int) -> None:
        """Read a zone line and register it (and start/end markers)."""
        kind, zone = self._read_zone(line, line_number)

        if zone.name in data.zones:
            raise ParseError(
                line_number, f"duplicate zone name '{zone.name}'")
        self._check_zone_overlap(data, zone, line_number)
        data.zones[zone.name] = zone

        if kind == "start_hub":
            if data.start_hub is not None:
                raise ParseError(
                    line_number, "duplicate start_hub declaration")
            data.start_hub = zone.name

        elif kind == "end_hub":
            if data.end_hub is not None:
                raise ParseError(
                    line_number, "duplicate end_hub declaration")
            data.end_hub = zone.name

    def _read_zone(self, line: str, line_number: int) -> tuple[str, Zone]:
        """Parse a zone declaration and return its kind and data.

        On start_hub and end_hub, max_drones is accepted but ignored.
        """
        if ":" not in line:
            raise ParseError(line_number, "invalid zone declaration")
        prefix, content = line.split(":", 1)
        prefix = prefix.strip()
        parts = content.replace("[", " [", 1).split()

        if len(parts) < 3:
            raise ParseError(
                line_number, "expected a name and two coordinates")
        if "-" in parts[0]:
            raise ParseError(line_number, "zone names cannot contain dashes")

        x, y = self._read_coordinates(parts[1:3], line_number)

        metadata: dict[str, str] = {}
        if parts[3:]:
            metadata = self._read_metadata(
                " ".join(parts[3:]), self.ZONE_METADATA, line_number)
        if prefix != "hub" and any(
            key not in ("color", "max_drones") for key in metadata
        ):
            raise ParseError(
                line_number,
                f"only color and max_drones are allowed on '{prefix}'",
            )

        zone_type = metadata.get("zone", "normal")
        if zone_type not in self.ZONE_TYPES:
            raise ParseError(line_number, f"invalid zone type '{zone_type}'")

        max_drones = 1
        if prefix == "hub" and "max_drones" in metadata:
            max_drones = positive_int(
                metadata["max_drones"], "max_drones", line_number)

        zone = Zone(
            name=parts[0],
            x=x,
            y=y,
            zone_type=zone_type,
            color=metadata.get("color", "none"),
            max_drones=max_drones,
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

    def _check_zone_overlap(
        self,
        data: MapData,
        zone: Zone,
        line_number: int,
    ) -> None:
        """Reject zones that share the same coordinates."""
        for existing in data.zones.values():
            if existing.x == zone.x and existing.y == zone.y:
                raise ParseError(
                    line_number,
                    f"zone '{zone.name}' overlaps with zone '{existing.name}'",
                )

    # ---------- Connections ----------

    def _add_connection(
        self,
        data: MapData,
        seen: set[LinkKey],
        line: str,
        line_number: int,
    ) -> None:
        """Read a connection line and register it."""
        connection = self._read_connection(line, line_number)

        for name in (connection.zone1, connection.zone2):
            if name not in data.zones:
                raise ParseError(line_number, f"unknown zone '{name}'")

        key = Graph.key(connection.zone1, connection.zone2)
        if key in seen:
            raise ParseError(
                line_number,
                "duplicate connection "
                f"'{connection.zone1}-{connection.zone2}'")
        seen.add(key)
        data.connections.append(connection)

    def _read_connection(self, line: str, line_number: int) -> Connection:
        """Parse 'connection: <zone1>-<zone2> [max_link_capacity=N]'."""
        match = self.CONNECTION_PATTERN.fullmatch(line)
        if match is None:
            raise ParseError(line_number, "invalid connection declaration")

        zone1, zone2, block = match.groups()
        if zone1 == zone2:
            raise ParseError(
                line_number, "a connection must link two different zones")

        capacity = 1
        if block is not None:
            metadata = self._read_metadata(
                block, {"max_link_capacity"}, line_number)
            capacity = positive_int(
                metadata["max_link_capacity"], "max_link_capacity",
                line_number)
        return Connection(zone1, zone2, capacity)

    # ---------- Shared: '[key=value ...]' blocks ----------

    def _read_metadata(
        self,
        block: str,
        allowed: set[str],
        line_number: int,
    ) -> dict[str, str]:
        """Read a '[key=value ...]' block into a dict."""
        if not (block.startswith("[") and block.endswith("]")):
            raise ParseError(line_number, "invalid metadata block")

        text = block[1:-1].strip()
        if not text:
            raise ParseError(line_number, "metadata block cannot be empty")

        metadata: dict[str, str] = {}
        for item in text.split():
            if self.METADATA_ITEM.fullmatch(item) is None:
                raise ParseError(
                    line_number, f"invalid metadata item '{item}'")
            key, value = item.split("=", 1)
            if key in metadata:
                raise ParseError(line_number, f"duplicate metadata '{key}'")
            if key not in allowed:
                raise ParseError(line_number, f"unknown metadata '{key}'")
            metadata[key] = value
        return metadata
