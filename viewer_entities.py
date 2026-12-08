"""The network on screen: roads, zones and the pool of animated drones."""

import math
from dataclasses import dataclass
from typing import Any

from ursina import Entity, destroy

import viewer_theme as theme
from checker import DroneSnapshot, TurnState
from models import Connection, MapData
from viewer_catalog import DroneSkin
from viewer_draw import Caption, Draw
from viewer_layout import (
    CONNECTION_SCALE,
    MAX_VISIBLE_DRONES,
    ZONE_SCALE,
    Geometry,
    NetworkLayout,
    Point,
    Rect,
    Segment,
)
from viewer_motion import (
    REVEAL_TIME,
    DroneAnimator,
    DroneTarget,
    Easing,
)
from viewer_theme import Palette

PULSE_TIME = 0.25
RAINBOW_STEP = 1.0 / 15.0
REVEAL_SPAN = 0.45
ROADS_TIME = 0.5
ARRIVAL_PULSE = 0.8
MIN_ZOOM = 0.6
MAX_ZOOM = 2.5


class ConnectionLayer:
    """Every connection of the map, drawn as a few merged meshes.

    Coordinates are relative to the center of the drawing area, so scaling
    `root` makes the whole road network grow from the middle.
    """

    def __init__(self, parent: Any, layout: NetworkLayout,
                 connections: list[Connection], blocked: set[str]) -> None:
        """Draw the roads; roads touching a blocked zone are dimmed."""
        area = layout.area
        self.root = Entity(parent=parent,
                           position=(area.cx, area.cy, theme.Z_ROAD))
        width = layout.node_radius * 0.5 * CONNECTION_SCALE
        pad = layout.node_radius * 0.28 * CONNECTION_SCALE
        links = [(c, self._local(layout, c.zone1),
                  self._local(layout, c.zone2)) for c in connections]
        usable: list[Segment] = []
        dead: list[Segment] = []
        outline: list[Segment] = []
        for conn, start, end in links:
            outline.append((start, end, width + pad))
            closed = conn.zone1 in blocked or conn.zone2 in blocked
            (dead if closed else usable).append((start, end, width))
        for segments, fill, z in ((outline, theme.ROAD_OUTLINE, 0.0),
                                  (dead, theme.ROAD_DEAD, -0.01),
                                  (usable, theme.ROAD, -0.02)):
            if segments:
                Draw.mesh(self.root, *Geometry.road(segments), fill, z=z)
        for conn, start, end in links:
            if conn.max_link_capacity > 1:
                self._badge(layout, conn.max_link_capacity, start, end)

    @staticmethod
    def _local(layout: NetworkLayout, name: str) -> Point:
        """Zone position relative to the center of the area."""
        x, y = layout.positions[name]
        return x - layout.area.cx, y - layout.area.cy

    def _badge(self, layout: NetworkLayout, capacity: int, start: Point,
               end: Point) -> None:
        """Show the capacity at the middle of a wide, long connection."""
        if math.dist(start, end) < layout.node_radius * 3.2:
            return
        x, y = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
        size = layout.node_radius * CONNECTION_SCALE
        Draw.disc(self.root, x, y, size, theme.INK_SOFT, -0.05)
        Draw.label(self.root, str(capacity), x, y, max(size * 22, 0.55),
                   theme.TEXT, theme.Z_LABEL)

    def set_scale(self, factor: float) -> None:
        """Scale the whole road network around the area center."""
        value = max(factor, 1e-3)
        self.root.scale = (value, value)


class ZoneView:
    """A zone block: pops in when revealed, bumps when a drone lands.

    Both effects scale `root` around the center of the block.
    """

    def __init__(self, parent: Any, name: str, kind: str, x: float,
                 y: float, radius: float, color_word: str, capacity: int,
                 show_name: bool) -> None:
        """Build the layers, the marks and the labels of the zone."""
        self.kind = kind
        self.radius = radius
        self.root = Entity(parent=parent, position=(x, y, theme.Z_ZONE))
        side = 2 * radius
        corner = side * 0.22
        self._rainbow = color_word.strip().lower() == "rainbow"
        self._rim_color = (Palette.rainbow(0.0) if self._rainbow else
                           Palette.named(color_word) or theme.NEUTRAL_RIM)
        Draw.rounded(self.root, 0, 0, side, side, corner,
                     theme.ROAD_OUTLINE, 0.0)
        self._rim = Draw.rounded(self.root, 0, 0, side * 0.86, side * 0.86,
                                 corner * 0.8, self._rim_color, -0.01)
        Draw.rounded(self.root, 0, 0, side * 0.68, side * 0.68,
                     corner * 0.6, theme.ZONE_FILL[kind], -0.02)
        self._decorate(capacity)
        self._title(name, show_name)
        self._hub = kind in ("start", "end")
        self._count: Caption | None = None
        self._delivered = False
        self._clock = 0.0
        self._rainbow_at = -RAINBOW_STEP
        self._reveal_delay: float | None = None
        self._pulse_at: float | None = None
        self._active = False

    def _title(self, name: str, show_name: bool) -> None:
        """Write START / END (below) or the zone name (above)."""
        r = self.radius
        size = max(r * 15, 0.6)
        if self.kind in ("start", "end"):
            Draw.label(self.root, self.kind.upper(), 0, -r * 1.45, size,
                       theme.INK)
        elif show_name:
            Draw.label(self.root, name, 0, r * 1.5, size, theme.INK)

    def _decorate(self, capacity: int) -> None:
        """Add the marks that tell the zone type and capacity apart."""
        r = self.radius
        root = self.root
        if self.kind == "blocked":
            Draw.disc(root, 0, 0, r * 1.15, theme.TEXT, -0.04)
            Draw.disc(root, 0, 0, r * 0.85, theme.ZONE_FILL["blocked"],
                      -0.05)
            Draw.block(root, 0, 0, r * 1.0, r * 0.2, theme.TEXT, -0.06,
                       45.0)
        elif self.kind == "restricted":
            Draw.label(root, "x2", 0, 0, max(r * 17, 0.6), theme.INK)
        elif self.kind == "priority":
            for angle in (0.0, 45.0):
                Draw.block(root, 0, 0, r * 0.62, r * 0.62, theme.TEXT,
                           -0.04, angle)
        if capacity > 1 and self.kind not in ("start", "end", "blocked"):
            Draw.disc(root, r * 0.95, r * 0.95, r * 0.9, theme.INK_SOFT,
                      -0.07)
            Draw.label(root, str(capacity), r * 0.95, r * 0.95,
                       max(r * 14, 0.55), theme.TEXT)

    def reveal(self, delay: float) -> None:
        """Hide the block now and make it pop in after `delay` seconds."""
        self._clock = 0.0
        self._rainbow_at = -RAINBOW_STEP
        self._reveal_delay = delay
        self._active = True
        self.root.scale = (1e-3, 1e-3)

    def pulse(self, delay: float = 0.0) -> None:
        """Make the block bump, for example when a drone lands."""
        self._pulse_at = self._clock + delay
        self._active = True

    def update(self, dt: float) -> None:
        """Advance the reveal and pulse effects."""
        if not self._active and not self._rainbow:
            return
        self._clock += dt
        if self._rainbow and self._clock - self._rainbow_at >= RAINBOW_STEP:
            # Recolor about 15 times a second, not every frame.
            self._rainbow_at = self._clock
            self._rim.color = Draw.tint(Palette.rainbow(self._clock * 0.2))
        if self._active:
            self._animate()

    def _animate(self) -> None:
        """Apply the reveal and pulse scale for this frame."""
        factor = 1.0
        if self._reveal_delay is not None:
            age = self._clock - self._reveal_delay
            factor *= Easing.out_back(age / REVEAL_TIME)
            if age >= REVEAL_TIME:
                self._reveal_delay = None
        if self._pulse_at is not None:
            age = self._clock - self._pulse_at
            factor *= Easing.bump(age, PULSE_TIME, 0.12)
            if age > PULSE_TIME:
                self._pulse_at = None
        size = max(factor, 1e-3)
        self.root.scale = (size, size)
        self._active = (self._reveal_delay is not None
                        or self._pulse_at is not None)

    def set_occupancy(self, count: int, visible: int) -> None:
        """Show how many drones are here when some are hidden."""
        show = count > visible or (self._hub and count > 1)
        text = f"x{count}" if show else ""
        if self._count is None:
            if not text:
                return
            y = -self.radius * (2.2 if self._hub else 1.55)
            self._count = Caption(self.root, text, 0, y,
                                  max(self.radius * 16, 0.6), theme.INK)
        self._count.set(text)

    def set_delivered(self, delivered: bool) -> None:
        """Light the end hub up once drones arrived."""
        if self.kind != "end" or self._rainbow:
            return
        if delivered != self._delivered:
            self._delivered = delivered
            self._rim.color = Draw.tint(
                theme.ACCENT if delivered else self._rim_color)


class DroneView:
    """One drone sprite, driven by the animator."""

    def __init__(self, parent: Any, texture: Any, aspect: float,
                 height: float) -> None:
        """Create a hidden sprite that keeps the image aspect ratio."""
        self._size = (height * aspect, height)
        self.entity = Entity(parent=parent, model="quad", texture=texture,
                             scale=self._size, enabled=False,
                             position=(0, 0, theme.Z_DRONE))

    def apply(self, x: float, y: float, visible: bool,
              scale_x: float = 1.0, scale_y: float = 1.0,
              lift: float = 0.0) -> None:
        """Draw the sprite at (x, y), floating `lift` above it."""
        self.entity.position = (x, y + lift, theme.Z_DRONE)
        self.entity.scale = (self._size[0] * scale_x,
                             self._size[1] * scale_y)
        # Toggling `enabled` is costly in Ursina: only when it changes.
        if self.entity.enabled != visible:
            self.entity.enabled = visible

    def set_texture(self, texture: Any) -> None:
        """Change the image."""
        self.entity.texture = texture


@dataclass
class View:
    """Zoom and pan of a network, kept by the screen across rebuilds."""

    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0


class NetworkView:
    """Generate and animate the drawing of a map.

    Everything comes from the parsed map. With `texture` set, a sprite is
    created per drone; without it only the empty network is drawn (menu
    preview). With `intro`, the roads grow from the center, the zones pop
    in as a wave, then the drones appear.
    """

    def __init__(self, parent: Any, data: MapData, area: Rect,
                 skin: DroneSkin | None = None, texture: Any = None,
                 intro: bool = False, view: View | None = None) -> None:
        """Draw the network inside `area`."""
        self.root = Entity(parent=parent)
        self.layout = NetworkLayout(data, area)
        self.view = view or View()
        self._intro = intro
        self._clock = 0.0
        blocked = {n for n, z in data.zones.items()
                   if z.zone_type == "blocked"}
        self._roads = ConnectionLayer(self.root, self.layout,
                                      data.connections, blocked)
        self.zones: dict[str, ZoneView] = {}
        for name, zone in data.zones.items():
            kind = ("start" if name == data.start_hub else
                    "end" if name == data.end_hub else zone.zone_type)
            x, y = self.layout.positions[name]
            self.zones[name] = ZoneView(
                self.root, name, kind, x, y,
                self.layout.node_radius * ZONE_SCALE, zone.color,
                zone.max_drones, self.layout.name_fits(name))
        if intro:
            self._start_intro()
        self.drones: dict[int, DroneView] = {}
        if skin is not None and texture is not None:
            self.drones = {
                i: DroneView(self.root, texture, skin.aspect,
                             self.layout.drone_height)
                for i in range(1, data.nb_drones + 1)}
        self.animator = DroneAnimator()
        self._placed = False
        self._apply_view()

    def zoom_by(self, factor: float) -> None:
        """Zoom around the center of the drawing area."""
        self.view.zoom = Geometry.clamp(self.view.zoom * factor,
                                        MIN_ZOOM, MAX_ZOOM)
        self._apply_view()

    def pan_by(self, dx: float, dy: float) -> None:
        """Move the network (the screen controls stay in place)."""
        self.view.pan_x += dx
        self.view.pan_y += dy
        self._apply_view()

    def _apply_view(self) -> None:
        """Apply zoom around the area center, then the pan offset."""
        area, view = self.layout.area, self.view
        self.root.position = (area.cx * (1.0 - view.zoom) + view.pan_x,
                              area.cy * (1.0 - view.zoom) + view.pan_y, 0.0)
        self.root.scale = (view.zoom, view.zoom)

    def _start_intro(self) -> None:
        """Schedule the wave: zones far from the center come last."""
        area = self.layout.area
        spread = {name: math.hypot(x - area.cx, y - area.cy)
                  for name, (x, y) in self.layout.positions.items()}
        farthest = max(spread.values(), default=0.0) or 1.0
        for name, zone in self.zones.items():
            zone.reveal(REVEAL_SPAN * spread[name] / farthest)
        self._roads.set_scale(0.0)

    def show_state(self, state: TurnState, duration: float = 0.0) -> None:
        """Send every drone where the backend says it is.

        With `duration` > 0 the drones fly there smoothly; otherwise they
        jump (after a rebuild, a restart, a step back...).
        """
        in_zone: dict[str, list[DroneSnapshot]] = {}
        in_flight: dict[frozenset[str], list[DroneSnapshot]] = {}
        for drone in state.drones:
            if drone.zone is not None:
                in_zone.setdefault(drone.zone, []).append(drone)
            elif drone.flight is not None:
                key = frozenset(drone.flight)
                in_flight.setdefault(key, []).append(drone)
        targets = self._targets(in_zone, in_flight)
        if self._placed:
            self.animator.go(targets, duration)
        else:
            self.animator.go(targets, 0.0,
                             REVEAL_SPAN + 0.1 if self._intro else None)
            self._placed = True
        for name, zone in self.zones.items():
            group = in_zone.get(name, [])
            zone.set_occupancy(len(group), MAX_VISIBLE_DRONES)
            zone.set_delivered(zone.kind == "end" and len(group) > 0)
            if duration > 0 and any(d.drone_id in state.moved
                                    for d in group):
                zone.pulse(duration * ARRIVAL_PULSE)
        self._apply()

    def _targets(self, in_zone: dict[str, list[DroneSnapshot]],
                 in_flight: dict[frozenset[str], list[DroneSnapshot]]
                 ) -> dict[int, DroneTarget]:
        """Where each drone sprite must be shown: zones, then links."""
        pos = self.layout.positions
        spots = [(pos[name], group) for name, group in in_zone.items()]
        for link, group in in_flight.items():
            (ax, ay), (bx, by) = (pos[name] for name in link)
            spots.append((((ax + bx) / 2, (ay + by) / 2), group))
        targets: dict[int, DroneTarget] = {}
        spread = self.layout.drone_height * 0.45
        for (x, y), group in spots:
            shown = Geometry.cluster(min(len(group), MAX_VISIBLE_DRONES),
                                     spread)
            for index, drone in enumerate(group):
                dx, dy = shown[index] if index < len(shown) else (0, 0)
                targets[drone.drone_id] = DroneTarget(
                    x + dx, y + dy, index < len(shown))
        return targets

    def update(self, dt: float) -> None:
        """Advance the intro, the zone effects and the drone flights."""
        self._clock += dt
        if self._intro:
            progress = Easing.clamp01(self._clock / ROADS_TIME)
            self._roads.set_scale(Easing.out_cubic(progress))
            self._intro = progress < 1.0
        for zone in self.zones.values():
            zone.update(dt)
        self.animator.tick(dt)
        self._apply()

    def _apply(self) -> None:
        """Push the animator samples (plus a gentle hover) to the sprites."""
        if not self._placed:
            return
        amplitude = self.layout.drone_height * 0.05
        for drone_id, view in self.drones.items():
            sample = self.animator.sample(drone_id)
            lift = max(Easing.hover(self._clock, drone_id * 1.7, amplitude)
                       + amplitude, 0.0)
            view.apply(sample.x, sample.y, sample.visible,
                       sample.scale_x, sample.scale_y, lift)

    def destroy(self) -> None:
        """Remove every entity of the network."""
        destroy(self.root)
