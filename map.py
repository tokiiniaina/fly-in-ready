"""Parse complete map files."""

from graph import Graph, LinkKey
from lines import LineReader
from map_data import MapData
from nb_drones import DroneCountParser
from parse_error import ParseError
from parser_function_connection import ConnectionParser
from parser_function_zone import ZoneParser
from src_zone import Zone


class MapParser:
    """Parse a map file into a MapData object."""

    def __init__(self) -> None:
        """Create the parsers used for each kind of line."""
        self._reader = LineReader()
        self._drones = DroneCountParser()
        self._zones = ZoneParser()
        self._connections = ConnectionParser()

    def parse(self, file_path: str) -> MapData:
        """Parse the drone count, zones and connections in a map file."""
        lines = self._reader.read(file_path)
        self._check_first_line(lines)

        data = MapData()
        seen: set[LinkKey] = set()

        for line_number, line in lines:
            self._read_line(data, seen, line_number, line)

        self._check_complete(data)
        return data

    def _check_first_line(self, lines: list[tuple[int, str]]) -> None:
        """Check that 'nb_drones' is the first declaration."""
        if not lines:
            raise ValueError("Empty map file")

        first_number, first_line = lines[0]
        if self._drones.is_declaration(first_line):
            return

        if not any(self._drones.is_declaration(line) for _, line in lines):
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
        """Send one line to the right parser and store the result."""
        keyword = line.split(":", 1)[0].strip()
        if self._drones.is_declaration(line):
            if data.nb_drones:
                raise ParseError(
                    line_number, "duplicate nb_drones declaration")
            data.nb_drones = self._drones.parse(line, line_number)

        elif keyword in ("hub", "start_hub", "end_hub"):
            self._add_zone(data, line, line_number)

        elif keyword == "connection":
            self._add_connection(data, seen, line, line_number)

        else:
            raise ParseError(
                line_number, f"unknown declaration '{line}'")

    def _add_zone(self, data: MapData, line: str, line_number: int) -> None:
        """Parse a zone line and register it (and start/end markers)."""
        kind, zone = self._zones.parse(line, line_number)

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

    def _add_connection(
        self,
        data: MapData,
        seen: set[LinkKey],
        line: str,
        line_number: int,
    ) -> None:
        """Parse a connection line and register it."""
        connection = self._connections.parse(line, line_number)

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

    def _check_complete(self, data: MapData) -> None:
        """Check that the map has a start and an end zone."""
        if data.start_hub is None:
            raise ValueError("Missing 'start_hub' declaration")
        if data.end_hub is None:
            raise ValueError("Missing 'end_hub' declaration")
