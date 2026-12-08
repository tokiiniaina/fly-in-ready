"""Screen furniture: the left HUD column and the timeline bar."""

from collections.abc import Callable
from typing import Any

from ursina import Entity

import viewer_theme as theme
from checker import TurnState
from viewer_adapter import SimulationResult
from viewer_draw import Caption, Draw, TextButton
from viewer_layout import Geometry, Rect
from viewer_motion import PlaybackController

HUD_WIDTH = 0.40
HUD_SCALE = 0.75
HUD_SPAN = HUD_WIDTH * HUD_SCALE
LEGEND = (("start", "START"), ("end", "END"), ("normal", "NORMAL"),
          ("priority", "PRIORITY"), ("restricted", "RESTRICTED"),
          ("blocked", "BLOCKED"))
TRACK_HEIGHT = 0.007
Z_TRACK = -0.4
Z_TEXT = -0.5


class Hud:
    """Left column: counters, playback controls, speed, map and quit.

    `actions` maps the button names (play, pause, restart, slower,
    faster, map, quit) to their callbacks.
    """

    def __init__(self, parent: Any, aspect: float, result: SimulationResult,
                 map_label: str,
                 actions: dict[str, Callable[[], None]]) -> None:
        """Build the HUD and anchor it to the left edge of the window."""
        self.root = Entity(parent=parent, scale=(HUD_SCALE, HUD_SCALE, 1),
                           position=(-aspect / 2 + 0.02, 0, 0))
        self.buttons: dict[str, TextButton] = {}
        self._total = result.data.nb_drones
        mid = self._mid = HUD_WIDTH / 2
        Draw.panel(self.root, mid, -0.04, HUD_WIDTH, 1.0)
        Draw.label(self.root, "FLY-IN", mid, 0.415, 1.9, theme.INK)
        self._left = self._stat("DRONES LEFT", 0.33)
        self._done = self._stat("DELIVERED", 0.25)
        self._status = self._stat("STATUS", 0.17)
        self._stat("OUTPUT", 0.09, "VALID" if result.valid else "INVALID",
                   theme.VALUE if result.valid else theme.WARN)
        for key, text, y in (("play", "PLAY", -0.005),
                             ("pause", "PAUSE", -0.065),
                             ("restart", "RESTART", -0.125)):
            self._button(key, text, mid, y, 0.30, 0.048, actions)
        Draw.label(self.root, "SPEED", mid, -0.185, 0.75, theme.LABEL)
        self._button("slower", "-", mid - 0.115, -0.235, 0.07, 0.045,
                     actions, 1.4)
        self._speed = Caption(self.root, "1x", mid, -0.235, 1.0, theme.VALUE)
        self._button("faster", "+", mid + 0.115, -0.235, 0.07, 0.045,
                     actions, 1.4)
        text = f"MAP: {map_label}"
        self._button("map", text, mid, -0.30, 0.34, 0.05, actions,
                     Geometry.fit_text(text, 1.0, 0.27))
        self._legend(result)
        self._button("quit", "QUIT", mid, -0.50, 0.14, 0.05, actions)

    def _stat(self, title: str, y: float, text: str = "",
              fill: str = theme.VALUE) -> Caption:
        """A title with its value under it; return the value caption."""
        Draw.label(self.root, title, self._mid, y, 0.75, theme.LABEL)
        return Caption(self.root, text, self._mid, y - 0.032, 1.0, fill)

    def _button(self, key: str, text: str, x: float, y: float,
                width: float, height: float,
                actions: dict[str, Callable[[], None]],
                size: float = 1.0) -> None:
        """Create the button `key` and remember it."""
        self.buttons[key] = TextButton(self.root, text, x, y, width, height,
                                       actions[key], size)

    def _legend(self, result: SimulationResult) -> None:
        """List only the zone kinds that exist on this map."""
        present = {z.zone_type for z in result.data.zones.values()}
        present |= {"start", "end"}
        kinds = [item for item in LEGEND if item[0] in present]
        for index, (kind, text) in enumerate(kinds):
            col, row = divmod(index, 3)
            x, y = 0.05 + col * 0.18, -0.365 - row * 0.038
            Draw.block(self.root, x, y, 0.028, 0.028, theme.ZONE_FILL[kind])
            Draw.label(self.root, text, x + 0.026, y, 0.68, theme.LABEL,
                       origin=(-0.5, 0))

    def refresh(self, controller: PlaybackController,
                state: TurnState) -> None:
        """Show the real simulation numbers (only what changed)."""
        self._left.set(f"{self._total - state.delivered:02d}")
        self._done.set(f"{state.delivered:02d}")
        self._status.set(controller.status.value)
        self._speed.set(f"{controller.speed:g}x")


class TimelineBar:
    """Horizontal bar under the map: progress and turn counter."""

    def __init__(self, parent: Any, area: Rect, total_turns: int) -> None:
        """Draw the bar inside `area` (camera.ui units)."""
        self._total = total_turns
        self.root = Entity(parent=parent, position=(area.cx, area.cy, 0))
        half = area.width / 2
        Draw.panel(self.root, 0, 0, area.width, area.height)
        Draw.label(self.root, "TURN", -half + 0.095, 0.017, 0.7,
                   theme.LABEL, Z_TEXT)
        self._turn = Caption(self.root, "", -half + 0.095, -0.013, 0.9,
                             theme.VALUE, Z_TEXT)
        self._x0 = -half + 0.20
        self._x1 = half - 0.12
        Draw.block(self.root, (self._x0 + self._x1) / 2, 0,
                   self._x1 - self._x0, TRACK_HEIGHT, theme.INK_SOFT,
                   Z_TRACK)
        self._fill = Draw.block(self.root, self._x0, 0, 1e-4, TRACK_HEIGHT,
                                theme.HOVER, Z_TRACK - 0.02)
        self._handle = Draw.disc(self.root, self._x0, 0, 0.026, theme.HOVER,
                                 Z_TRACK - 0.08)
        self._percent = Caption(self.root, "", half - 0.06, 0, 0.9,
                                theme.VALUE, Z_TEXT)
        self.update(0, 0.0)

    def update(self, turn: int, fraction: float) -> None:
        """Move the marker; texts change only when needed."""
        frac = Geometry.clamp(fraction, 0.0, 1.0)
        x = self._x0 + (self._x1 - self._x0) * frac
        self._fill.position = ((self._x0 + x) / 2, 0, Z_TRACK - 0.02)
        self._fill.scale = (max(x - self._x0, 1e-4), TRACK_HEIGHT)
        self._handle.position = (x, 0, Z_TRACK - 0.08)
        self._turn.set(f"{turn:02d} / {self._total:02d}")
        self._percent.set(f"{round(frac * 100)}%")
