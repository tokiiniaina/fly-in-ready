"""One zone of the network: a bordered block."""

from typing import Any

from ursina import Entity

import viewer_theme as theme
from viewer_animation import (
    REVEAL_TIME,
    bump,
    clamp01,
    ease_out_back,
)
from viewer_shapes import (
    block,
    clean,
    label,
    rounded_block,
    smooth_disc,
    tint,
)

PULSE_TIME = 0.25
RAINBOW_STEP = 1.0 / 15.0


class ZoneView:
    """Draw a zone from its type, its map color and its capacity.

    The block grows in when revealed and pulses when a drone lands. Both
    effects scale `root` around the center of the block.
    """

    def __init__(self, parent: Any, name: str, kind: str, x: float,
                 y: float, radius: float, color_word: str, capacity: int,
                 show_name: bool) -> None:
        """Build the layers, the marks and the labels of the zone."""
        self.name = name
        self.kind = kind
        self.radius = radius
        self.root = Entity(parent=parent, position=(x, y, theme.Z_ZONE))
        side = 2 * radius
        corner = side * 0.22
        self._rainbow = color_word.strip().lower() == "rainbow"
        rim = (theme.rainbow_color(0.0) if self._rainbow
               else theme.map_color(color_word) or theme.NEUTRAL_RIM)
        self._rim_color = rim
        rounded_block(self.root, 0, 0, side, side, corner,
                      theme.ROAD_OUTLINE, 0.0)
        self._rim = rounded_block(self.root, 0, 0, side * 0.86,
                                  side * 0.86, corner * 0.8, rim, -0.01)
        rounded_block(self.root, 0, 0, side * 0.68, side * 0.68,
                      corner * 0.6, theme.ZONE_FILL[kind], -0.02)
        self._decorate(capacity)
        self._title(show_name)
        # The occupancy text is created the first time it is needed.
        hub = kind in ("start", "end")
        self._count: Any = None
        self._count_text = ""
        self._count_y = -radius * (2.2 if hub else 1.55)
        self._delivered = False
        self._clock = 0.0
        self._rainbow_at = -RAINBOW_STEP
        self._reveal_delay: float | None = None
        self._pulse_at: float | None = None
        self._active = False

    def _title(self, show_name: bool) -> None:
        """Write START / END (below) or the zone name (above)."""
        r = self.radius
        size = max(r * 15, 0.6)
        if self.kind in ("start", "end"):
            text = "START" if self.kind == "start" else "END"
            label(self.root, text, 0, -r * 1.45, size, theme.INK,
                  theme.Z_LABEL)
        elif show_name:
            label(self.root, self.name, 0, r * 1.5, size, theme.INK,
                  theme.Z_LABEL)

    def _decorate(self, capacity: int) -> None:
        """Add the marks that tell the zone type and capacity apart."""
        r = self.radius
        root = self.root
        if self.kind == "blocked":
            smooth_disc(root, 0, 0, r * 1.15, theme.TEXT, -0.04)
            smooth_disc(root, 0, 0, r * 0.85, theme.ZONE_FILL["blocked"],
                        -0.05)
            block(root, 0, 0, r * 1.0, r * 0.2, theme.TEXT, -0.06, 45.0)
        elif self.kind == "restricted":
            label(root, "x2", 0, 0, max(r * 17, 0.6), theme.INK,
                  theme.Z_LABEL)
        elif self.kind == "priority":
            for angle in (0.0, 45.0):
                block(root, 0, 0, r * 0.62, r * 0.62, theme.TEXT, -0.04,
                      angle)
        if capacity > 1 and self.kind not in ("start", "end", "blocked"):
            smooth_disc(root, r * 0.95, r * 0.95, r * 0.9,
                        theme.INK_SOFT, -0.07)
            label(root, str(capacity), r * 0.95, r * 0.95,
                  max(r * 14, 0.55), theme.TEXT, theme.Z_LABEL)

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
        if self._rainbow:
            self._tint_rainbow()
        if self._active:
            self._animate()

    def _tint_rainbow(self) -> None:
        """Recolor the rim of a rainbow zone (about 15 times a second)."""
        if self._clock - self._rainbow_at < RAINBOW_STEP:
            return
        self._rainbow_at = self._clock
        self._rim.color = tint(theme.rainbow_color(self._clock * 0.2))

    def _animate(self) -> None:
        """Apply the reveal and pulse scale for this frame."""
        factor = 1.0
        if self._reveal_delay is not None:
            age = self._clock - self._reveal_delay
            factor *= ease_out_back(clamp01(age / REVEAL_TIME))
            if age >= REVEAL_TIME:
                self._reveal_delay = None
        if self._pulse_at is not None:
            age = self._clock - self._pulse_at
            factor *= bump(age, PULSE_TIME, 0.12)
            if age > PULSE_TIME:
                self._pulse_at = None
        size = max(factor, 1e-3)
        self.root.scale = (size, size)
        self._active = (self._reveal_delay is not None
                        or self._pulse_at is not None)

    def set_occupancy(self, count: int, visible: int) -> None:
        """Show how many drones are here (text rewritten only on change)."""
        hub = self.kind in ("start", "end")
        show = count > visible or (hub and count > 1)
        text = f"x{count}" if show else ""
        if text == self._count_text:
            return
        self._count_text = text
        if self._count is None:
            self._count = label(
                self.root, text, 0, self._count_y,
                max(self.radius * 16, 0.6), theme.INK, theme.Z_LABEL)
            return
        self._count.text = clean(text)

    def set_delivered(self, delivered: bool) -> None:
        """Light the end hub up once (recolored only on change)."""
        if self.kind != "end" or self._rainbow:
            return
        if delivered == self._delivered:
            return
        self._delivered = delivered
        self._rim.color = tint(
            theme.ACCENT if delivered else self._rim_color)
