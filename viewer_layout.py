"""Pure geometry (no Ursina): flat meshes, map layout, text fitting."""

import itertools
import math
from dataclasses import dataclass

from models import MapData

Point = tuple[float, float]
Vertex = tuple[float, float, float]
Triangle = tuple[int, int, int]
MeshData = tuple[list[Vertex], list[Triangle]]
Segment = tuple[Point, Point, float]

MAX_VISIBLE_DRONES = 4
ZONE_SCALE = 0.8
CONNECTION_SCALE = 0.8
CHAR_WIDTH = 0.0145


class Geometry:
    """Pure helpers: shapes as (vertices, triangles), sizes, fits."""

    @staticmethod
    def clamp(value: float, low: float, high: float) -> float:
        """Limit a value to [low, high]."""
        return max(low, min(high, value))

    @staticmethod
    def circle(radius: float, segments: int = 16) -> list[Point]:
        """Points of a circle around the origin, counter-clockwise."""
        return [(radius * math.cos(2 * math.pi * i / segments),
                 radius * math.sin(2 * math.pi * i / segments))
                for i in range(segments)]

    @staticmethod
    def rounded_rect(width: float, height: float, radius: float,
                     segments: int = 6) -> list[Point]:
        """Points of a rounded rectangle around the origin."""
        radius = max(min(radius, width / 2, height / 2), 0.0)
        hw, hh = width / 2 - radius, height / 2 - radius
        corners = ((hw, hh, 0.0), (-hw, hh, 90.0),
                   (-hw, -hh, 180.0), (hw, -hh, 270.0))
        points: list[Point] = []
        for cx, cy, start in corners:
            for i in range(segments + 1):
                angle = math.radians(start + 90.0 * i / segments)
                points.append((cx + radius * math.cos(angle),
                               cy + radius * math.sin(angle)))
        return points

    @staticmethod
    def fan(points: list[Point], center: Point = (0.0, 0.0),
            offset: int = 0) -> MeshData:
        """Triangulate a convex outline around `center`.

        `offset` is the index of the first vertex in the final mesh, so
        several fans can be merged.
        """
        vertices: list[Vertex] = [(center[0], center[1], 0.0)]
        vertices += [(x + center[0], y + center[1], 0.0) for x, y in points]
        count = len(points)
        triangles = [(offset, offset + i, offset + i + 1)
                     for i in range(1, count)]
        triangles.append((offset, offset + count, offset + 1))
        return vertices, triangles

    @staticmethod
    def quad(start: Point, end: Point, width: float,
             offset: int = 0) -> MeshData:
        """Two triangles covering a thick segment (none for a point)."""
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy)
        if length < 1e-9:
            return [], []
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        vertices: list[Vertex] = [
            (start[0] + nx, start[1] + ny, 0.0),
            (start[0] - nx, start[1] - ny, 0.0),
            (end[0] - nx, end[1] - ny, 0.0),
            (end[0] + nx, end[1] + ny, 0.0),
        ]
        return vertices, [(offset, offset + 1, offset + 2),
                          (offset, offset + 2, offset + 3)]

    @staticmethod
    def chevron(direction: int, size: float, width: float) -> MeshData:
        """A '<' (direction -1) or '>' (direction +1) made of two bars."""
        tip = (direction * size / 2, 0.0)
        back_x = -direction * size / 2
        vertices: list[Vertex] = []
        triangles: list[Triangle] = []
        for back_y in (size, -size):
            new_v, new_t = Geometry.quad((back_x, back_y), tip, width,
                                         len(vertices))
            vertices += new_v
            triangles += new_t
        return vertices, triangles

    @staticmethod
    def road(segments: list[Segment]) -> MeshData:
        """Merge thick segments, each with two round ends, in one mesh."""
        vertices: list[Vertex] = []
        triangles: list[Triangle] = []
        for start, end, width in segments:
            new_v, new_t = Geometry.quad(start, end, width, len(vertices))
            vertices += new_v
            triangles += new_t
            for point in (start, end):
                new_v, new_t = Geometry.fan(
                    Geometry.circle(width / 2, 10), point, len(vertices))
                vertices += new_v
                triangles += new_t
        return vertices, triangles

    @staticmethod
    def cluster(count: int, spread: float) -> list[Point]:
        """Spread `count` drones around a point, without overlap."""
        if count <= 1:
            return [(0.0, 0.0)] * count
        return [(spread * math.cos(math.pi / 2 + 2 * math.pi * i / count),
                 spread * math.sin(math.pi / 2 + 2 * math.pi * i / count))
                for i in range(count)]

    @staticmethod
    def cover(window_aspect: float, image_aspect: float
              ) -> tuple[float, float]:
        """Size of a background that covers camera.ui (height 1)."""
        if window_aspect >= image_aspect:
            return window_aspect, window_aspect / image_aspect
        return image_aspect, 1.0

    @staticmethod
    def fit_text(text: str, base: float, max_width: float) -> float:
        """Text scale that keeps `text` within `max_width`."""
        if not text:
            return base
        return min(base, max_width / (len(text) * CHAR_WIDTH))


@dataclass(frozen=True)
class Rect:
    """A rectangle in camera.ui units, given by center and size."""

    cx: float
    cy: float
    width: float
    height: float


class NetworkLayout:
    """Map coordinates to screen positions and element sizes.

    The map is centered in the area and scaled uniformly (never above
    `max_unit`), so topology is kept and a tiny map stays small.
    """

    def __init__(self, data: MapData, area: Rect,
                 margin: float = 0.07, max_unit: float = 0.2) -> None:
        """Compute the screen position of every zone."""
        self.area = area
        margin = min(margin, 0.25 * min(area.width, area.height))
        xs = [zone.x for zone in data.zones.values()]
        ys = [zone.y for zone in data.zones.values()]
        limits = [max_unit]
        if max(xs) > min(xs):
            limits.append((area.width - 2 * margin) / (max(xs) - min(xs)))
        if max(ys) > min(ys):
            limits.append((area.height - 2 * margin) / (max(ys) - min(ys)))
        unit = max(min(limits), 1e-4)
        mid_x, mid_y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        self.positions: dict[str, Point] = {
            name: (area.cx + (zone.x - mid_x) * unit,
                   area.cy + (zone.y - mid_y) * unit)
            for name, zone in data.zones.items()}
        self.gap = self._min_gap(data)
        self.node_radius = (0.05 if self.gap is None else
                            Geometry.clamp(0.32 * self.gap, 0.011, 0.06))

    def _min_gap(self, data: MapData) -> float | None:
        """Smallest on-screen distance between two zones."""
        pairs = [(c.zone1, c.zone2) for c in data.connections]
        if len(self.positions) <= 300:
            pairs += itertools.combinations(self.positions, 2)
        dists = (math.dist(self.positions[a], self.positions[b])
                 for a, b in pairs)
        return min((d for d in dists if d > 1e-9), default=None)

    def name_fits(self, name: str) -> bool:
        """Tell whether a zone name fits between two neighbor zones."""
        if self.gap is None:
            return True
        size = max(self.node_radius * 15, 0.6)
        return len(name) * CHAR_WIDTH * size * 1.25 <= self.gap

    @property
    def drone_height(self) -> float:
        """Height of a drone sprite."""
        return Geometry.clamp(self.node_radius * 1.7, 0.03, 0.085)
