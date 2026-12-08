"""Data of a map: zones, connections and the map itself."""

from dataclasses import dataclass, field

Link = frozenset[str]
ENTRY_COST = {"normal": 1, "priority": 1, "restricted": 2}


@dataclass
class Zone:
    """A zone of the drone network."""

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str = "none"
    max_drones: int = 1


@dataclass
class Connection:
    """A connection between two zones."""

    zone1: str
    zone2: str
    max_link_capacity: int = 1

    @property
    def link(self) -> Link:
        """The two zone names, whatever the direction."""
        return frozenset((self.zone1, self.zone2))


@dataclass
class MapData:
    """Everything read from a map file."""

    nb_drones: int = 0
    zones: dict[str, Zone] = field(default_factory=dict)
    connections: list[Connection] = field(default_factory=list)
    start_hub: str | None = None
    end_hub: str | None = None

    def hubs(self) -> tuple[str, str]:
        """Return (start, end); raise ValueError if one is missing."""
        if self.start_hub is None or self.end_hub is None:
            raise ValueError("the map needs a start_hub and an end_hub")
        return self.start_hub, self.end_hub
