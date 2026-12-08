"""Maps and drone sprites found on disk, and the viewer selection."""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image
from ursina import Texture

import viewer_theme as theme
from map_parser import MapParser
from models import MapData

DIFFICULTIES = ("EASY", "MEDIUM", "HARD", "CHALLENGER")
SKIN_ORDER = ("SPHERE", "SPIDER", "ROVER", "CUBE")
HEADER = re.compile(r"#\s*(easy|medium|hard|challenger)\b", re.IGNORECASE)


@dataclass(frozen=True)
class MapEntry:
    """A map file found on disk, with its parsing result."""

    path: Path
    label: str
    difficulty: str | None
    data: MapData | None = None
    error: str | None = None

    @property
    def valid(self) -> bool:
        """Tell whether the map was parsed without error."""
        return self.data is not None

    def summary(self) -> str:
        """Return a one-line description, or the parsing error."""
        if self.data is None:
            return f"INVALID: {self.error}"
        parts = [self.difficulty] if self.difficulty else []
        parts += [f"{self.data.nb_drones} DRONES",
                  f"{len(self.data.zones)} ZONES"]
        return " / ".join(parts)


class MapCatalog:
    """Find every map file under a directory and parse it."""

    def __init__(self, root: Path = theme.MAPS_DIR) -> None:
        """Remember the directory to scan."""
        self._root = root

    def discover(self) -> list[MapEntry]:
        """Return the maps sorted by difficulty, then by path."""
        if not self._root.is_dir():
            return []
        entries = [self.load(path)
                   for path in sorted(self._root.rglob("*.txt"))]
        return sorted(entries, key=self._sort_key)

    @staticmethod
    def _sort_key(entry: MapEntry) -> tuple[int, str]:
        """Order by difficulty rank (unknown last) and by path."""
        rank = (DIFFICULTIES.index(entry.difficulty)
                if entry.difficulty in DIFFICULTIES else len(DIFFICULTIES))
        return rank, str(entry.path)

    def load(self, path: Path) -> MapEntry:
        """Parse one map file; a parsing failure is stored, not raised."""
        difficulty = self._difficulty(path)
        name = re.sub(r"^\d+_", "", path.stem).upper()
        if difficulty and not name.startswith(difficulty):
            name = f"{difficulty}_{name}"
        try:
            data = MapParser().parse(str(path))
        except (OSError, ValueError) as error:
            return MapEntry(path, name, difficulty, error=str(error))
        return MapEntry(path, name, difficulty, data=data)

    def _difficulty(self, path: Path) -> str | None:
        """Read the difficulty from a parent folder or the file header."""
        try:
            folders = path.relative_to(self._root).parts[:-1]
        except ValueError:
            folders = ()
        for folder in folders:
            if folder.upper() in DIFFICULTIES:
                return folder.upper()
        try:
            with path.open("r", encoding="utf-8", errors="ignore") as file:
                head = [file.readline() for _ in range(6)]
        except OSError:
            return None
        for line in head:
            match = HEADER.match(line.strip())
            if match:
                return match.group(1).upper()
        return None


@dataclass(frozen=True)
class DroneSkin:
    """One selectable drone sprite."""

    name: str
    path: Path
    aspect: float


class DroneCatalog:
    """Find the drone sprites (assets/drones/drone_*.png)."""

    def __init__(self, root: Path = theme.DRONES_DIR) -> None:
        """Remember the sprite directory."""
        self._root = root

    def discover(self) -> list[DroneSkin]:
        """Return the sprites, known ones first in their usual order.

        Raises:
            FileNotFoundError: If no sprite exists.
        """
        skins = []
        for path in sorted(self._root.glob("drone_*.png")):
            with Image.open(path) as image:
                aspect = image.width / image.height
            skins.append(DroneSkin(path.stem[6:].upper(), path, aspect))
        if not skins:
            raise FileNotFoundError(
                f"no drone sprite found in '{self._root}'")
        return sorted(skins, key=lambda s: (
            SKIN_ORDER.index(s.name) if s.name in SKIN_ORDER
            else len(SKIN_ORDER), s.name))


@dataclass
class ViewerSession:
    """The discovered maps and skins, and what is selected."""

    skins: list[DroneSkin]
    catalog: MapCatalog = field(default_factory=MapCatalog)
    maps: list[MapEntry] = field(default_factory=list)
    map_index: int = 0
    skin_index: int = 0
    _textures: dict[str, Any] = field(default_factory=dict)

    @property
    def entry(self) -> MapEntry | None:
        """The selected map, None when no map exists."""
        return self.maps[self.map_index] if self.maps else None

    @property
    def skin(self) -> DroneSkin:
        """The selected drone sprite."""
        return self.skins[self.skin_index]

    def texture(self, skin: DroneSkin) -> Any:
        """Return the (cached) texture of a sprite."""
        if skin.name not in self._textures:
            self._textures[skin.name] = Texture(skin.path)
        return self._textures[skin.name]

    def move_map(self, delta: int) -> None:
        """Select the next or previous map (wraps around)."""
        if self.maps:
            self.map_index = (self.map_index + delta) % len(self.maps)

    def move_skin(self, delta: int) -> None:
        """Select the next or previous sprite (wraps around)."""
        self.skin_index = (self.skin_index + delta) % len(self.skins)

    def select(self, path: Path) -> None:
        """Select the map at `path`, loading it if the list lacks it."""
        wanted = path.resolve()
        for index, entry in enumerate(self.maps):
            if entry.path.resolve() == wanted:
                self.map_index = index
                return
        self.maps.append(self.catalog.load(wanted))
        self.map_index = len(self.maps) - 1

    def reload_maps(self) -> None:
        """Rescan the maps, keeping the current one selected."""
        current = self.entry
        self.maps = self.catalog.discover()
        self.map_index = 0
        if current is not None:
            self.select(current.path)
