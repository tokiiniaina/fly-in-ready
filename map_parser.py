"""Parse a map file into a MapData."""

import re

from models import Connection, Link, MapData, Zone


class MapParser:
    """Read a map file line by line, checking each line as we go.

    Flow: read the lines -> check 'nb_drones' comes first -> handle each
    line (drones, zone or connection) -> check start and end exist.
    """

    MAX_DRONES = 1000
    MAX_VALUE = 10 ** 9
    ZONE_PREFIXES = ("hub", "start_hub", "end_hub")
    ZONE_TYPES = ("normal", "blocked", "restricted", "priority")
    ZONE_KEYS = ("zone", "color", "max_drones")
    METADATA_ITEM = re.compile(r"[a-z_]+=[^\s=\[\]]+")  # like color=red

    def __init__(self) -> None:
        """Start with an empty map, at no line."""
        self._data = MapData()
        self._links: set[Link] = set()
        self._line = 0

    def parse(self, file_path: str) -> MapData:
        """Return the MapData of a map file (raise ValueError if wrong)."""
        self._data = MapData()
        self._links = set()
        lines = []
        with open(file_path, "r", encoding="utf-8") as file:
            for number, raw in enumerate(file, start=1):
                text = raw.split("#", 1)[0].strip()
                if text:
                    lines.append((number, text))
        self._check_first_line(lines)
        for number, text in lines:
            self._line = number
            self._read_line(text)
        if self._data.start_hub is None:
            raise ValueError("Missing 'start_hub' declaration")
        if self._data.end_hub is None:
            raise ValueError("Missing 'end_hub' declaration")
        return self._data

    def _error(self, cause: str) -> ValueError:
        """Build an error that tells the line being read."""
        return ValueError(f"Line {self._line}: {cause}")

    @staticmethod
    def _is_drone_line(line: str) -> bool:
        """Tell if the line is 'nb_drones: ...' (spaces before ':' ok)."""
        return ":" in line and line.split(":", 1)[0].strip() == "nb_drones"

    def _check_first_line(self, lines: list[tuple[int, str]]) -> None:
        """Check that the file is not empty and starts with 'nb_drones'."""
        if not lines:
            raise ValueError("Empty map file")
        if self._is_drone_line(lines[0][1]):
            return
        if not any(self._is_drone_line(text) for _, text in lines):
            raise ValueError("Missing 'nb_drones' declaration")
        self._line = lines[0][0]
        raise self._error("'nb_drones' must be the first declaration")

    def _read_line(self, line: str) -> None:
        """Send one line to the method that reads its kind of declaration."""
        keyword = line.split(":", 1)[0].strip()
        if self._is_drone_line(line):
            self._read_drone_count(line)
        elif keyword in self.ZONE_PREFIXES:
            self._read_zone(line)
        elif keyword == "connection":
            self._read_connection(line)
        elif line.split()[0] in (*self.ZONE_PREFIXES, "connection"):
            raise self._error(f"missing ':' after '{line.split()[0]}'")
        else:
            raise self._error(f"unknown declaration '{line}'")

    def _to_int(self, text: str) -> int | None:
        """Turn digits into an int; None if not digits; huge -> MAX + 1."""
        if not (text.isascii() and text.isdigit()):
            return None
        digits = text.lstrip("0") or "0"
        if len(digits) > len(str(self.MAX_VALUE)):
            return self.MAX_VALUE + 1
        return int(digits)

    def _positive_int(self, text: str, name: str, maximum: int) -> int:
        """Turn a text into an integer from 1 to maximum, or raise."""
        number = self._to_int(text)
        if not number:
            raise self._error(f"{name} must be a positive integer")
        if number > maximum:
            raise self._error(f"{name} must not exceed {maximum}")
        return number

    def _coordinate(self, text: str) -> int:
        """Turn a text like '-12' into an integer (zero and sign allowed)."""
        sign = -1 if text.startswith("-") else 1
        number = self._to_int(text[1:] if text[:1] in ("+", "-") else text)
        if number is None:
            raise self._error("coordinates must be integers")
        if number > self.MAX_VALUE:
            raise self._error("coordinates must be between "
                              f"-{self.MAX_VALUE} and {self.MAX_VALUE}")
        return sign * number

    def _read_drone_count(self, line: str) -> None:
        """Read 'nb_drones: <number>'."""
        if self._data.nb_drones:
            raise self._error("duplicate nb_drones declaration")
        self._data.nb_drones = self._positive_int(
            line.split(":", 1)[1].strip(), "number of drones",
            self.MAX_DRONES)

    def _read_metadata(self, block: str, allowed: tuple[str, ...]
                       ) -> dict[str, str]:
        """Read a '[key=value key=value]' block into a dict."""
        if not (block.startswith("[") and block.endswith("]")):
            raise self._error("invalid metadata block")
        items = block[1:-1].split()
        if not items:
            raise self._error("metadata block cannot be empty")
        metadata: dict[str, str] = {}
        for item in items:
            if not self.METADATA_ITEM.fullmatch(item):
                raise self._error(f"invalid metadata item '{item}'")
            key, value = item.split("=", 1)
            if key in metadata:
                raise self._error(f"duplicate metadata '{key}'")
            if key not in allowed:
                raise self._error(f"unknown metadata '{key}'")
            metadata[key] = value
        return metadata

    def _read_zone(self, line: str) -> None:
        """Read '<prefix>: <name> <x> <y> [metadata]' and add the zone."""
        if ":" not in line:
            raise self._error("invalid zone declaration")
        prefix, content = line.split(":", 1)
        prefix = prefix.strip()
        before_bracket, bracket, after_bracket = content.partition("[")
        words = before_bracket.split()
        if len(words) < 3:
            raise self._error("expected a name and two coordinates")
        name = words[0]
        if "-" in name:
            raise self._error("zone names cannot contain dashes")
        x, y = self._coordinate(words[1]), self._coordinate(words[2])
        if len(words) > 3:
            raise self._error("invalid metadata block")
        metadata = {}
        if bracket:
            metadata = self._read_metadata(
                bracket + after_bracket, self.ZONE_KEYS)
        zone_type = metadata.get("zone", "normal")
        if zone_type not in self.ZONE_TYPES:
            raise self._error(f"invalid zone type '{zone_type}'")
        if prefix != "hub" and zone_type == "blocked":
            raise self._error(f"'{prefix}' cannot be a blocked zone")
        max_drones = 1  # on start_hub and end_hub, max_drones is ignored
        if prefix == "hub" and "max_drones" in metadata:
            max_drones = self._positive_int(
                metadata["max_drones"], "max_drones", self.MAX_VALUE)

        if name in self._data.zones:
            raise self._error(f"duplicate zone name '{name}'")
        for other in self._data.zones.values():
            if (other.x, other.y) == (x, y):
                raise self._error(
                    f"zone '{name}' overlaps with zone '{other.name}'")
        if prefix == "start_hub" and self._data.start_hub is not None:
            raise self._error("duplicate start_hub declaration")
        if prefix == "end_hub" and self._data.end_hub is not None:
            raise self._error("duplicate end_hub declaration")
        self._data.zones[name] = Zone(
            name, x, y, zone_type, metadata.get("color", "none"), max_drones)
        if prefix == "start_hub":
            self._data.start_hub = name
        elif prefix == "end_hub":
            self._data.end_hub = name

    def _read_connection(self, line: str) -> None:
        """Read 'connection: <zone1>-<zone2> [max_link_capacity=N]'."""
        words = line[len("connection:"):].split(maxsplit=1)
        names = words[0].split("-") if words else []
        if (not line.startswith("connection:") or len(names) != 2
                or "" in names):
            raise self._error("invalid connection declaration")
        zone1, zone2 = names
        if zone1 == zone2:
            raise self._error("a connection must link two different zones")
        capacity = 1
        if len(words) == 2:
            metadata = self._read_metadata(words[1], ("max_link_capacity",))
            capacity = self._positive_int(
                metadata["max_link_capacity"], "max_link_capacity",
                self.MAX_VALUE)
        for name in names:
            if name not in self._data.zones:
                raise self._error(f"unknown zone '{name}'")
        connection = Connection(zone1, zone2, capacity)
        if connection.link in self._links:
            raise self._error(f"duplicate connection '{zone1}-{zone2}'")
        self._links.add(connection.link)
        self._data.connections.append(connection)
