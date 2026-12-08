"""Horizontal bar under the map: simulation progress and turn counter."""

from typing import Any

from ursina import Entity

import viewer_theme as theme
from viewer_layout import Rect
from viewer_shapes import block, label, panel, smooth_disc

TRACK_HEIGHT = 0.007
Z_TRACK = -0.4
Z_TEXT = -0.5


class TimelineBar:
    """Show how far the simulation went, turn by turn."""

    def __init__(self, parent: Any, area: Rect, total_turns: int) -> None:
        """Draw the bar inside `area` (camera.ui units)."""
        self._total = total_turns
        self._turn_text = ""
        self._percent_text = ""
        self.root = Entity(parent=parent, position=(area.cx, area.cy, 0))
        half = area.width / 2
        panel(self.root, 0, 0, area.width, area.height)
        label(self.root, "TURN", -half + 0.095, 0.017, 0.7, theme.LABEL,
              Z_TEXT)
        self._turn = label(self.root, "", -half + 0.095, -0.013, 0.9,
                           theme.VALUE, Z_TEXT)
        self._x0 = -half + 0.20
        self._x1 = half - 0.12
        block(self.root, (self._x0 + self._x1) / 2, 0,
              self._x1 - self._x0, TRACK_HEIGHT, theme.INK_SOFT, Z_TRACK)
        self._fill = block(self.root, self._x0, 0, 1e-4, TRACK_HEIGHT,
                           theme.HOVER, Z_TRACK - 0.02)
        self._handle = smooth_disc(self.root, self._x0, 0, 0.026,
                                   theme.HOVER, Z_TRACK - 0.08)
        self._percent = label(self.root, "", half - 0.06, 0, 0.9,
                              theme.VALUE, Z_TEXT)
        self.update(0, 0.0)

    def update(self, turn: int, fraction: float) -> None:
        """Move the marker; texts are rewritten only when they change."""
        frac = max(0.0, min(1.0, fraction))
        x = self._x0 + (self._x1 - self._x0) * frac
        self._fill.position = ((self._x0 + x) / 2, 0, Z_TRACK - 0.02)
        self._fill.scale = (max(x - self._x0, 1e-4), TRACK_HEIGHT)
        self._handle.position = (x, 0, Z_TRACK - 0.08)
        turn_text = f"{turn:02d} / {self._total:02d}"
        if turn_text != self._turn_text:
            self._turn_text = turn_text
            self._turn.text = turn_text
        percent_text = f"{round(frac * 100)}%"
        if percent_text != self._percent_text:
            self._percent_text = percent_text
            self._percent.text = percent_text
