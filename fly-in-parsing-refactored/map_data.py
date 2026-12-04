
"""Define the MapData data model."""

from dataclasses import dataclass, field

from connection import Connection
from zone import Zone


@dataclass
class MapData:
    """Store all parsed map information."""

    nb_drones: int | None = None
    zones: dict[str, Zone] = field(default_factory=dict)
    connections: list[Connection] = field(default_factory=list)
    start_hub: str | None = None
    end_hub: str | None = None
