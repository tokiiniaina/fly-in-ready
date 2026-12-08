"""The textual head-up display of the simulation screen."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ursina import Entity

from map_data import MapData
import viewer_theme as theme
from viewer_adapters_simulation_adapter import (
    SimulationResult,
    TurnState,
)
from viewer_layout import fit_size
from viewer_playback import PlaybackController
from viewer_shapes import block, label, panel, tint
from viewer_ui_controls import TextButton

HUD_WIDTH = 0.40
HUD_SCALE = 0.75
HUD_SPAN = HUD_WIDTH * HUD_SCALE
LEGEND: tuple[tuple[str, str], ...] = (
    ("start", "START"), ("end", "END"), ("normal", "NORMAL"),
    ("priority", "PRIORITY"), ("restricted", "RESTRICTED"),
    ("blocked", "BLOCKED"),
)


@dataclass(frozen=True)
class HudActions:
    """Callbacks triggered by the HUD buttons."""

    play: Callable[[], None]
    pause: Callable[[], None]
    restart: Callable[[], None]
    slower: Callable[[], None]
    faster: Callable[[], None]
    back: Callable[[], None]
    quit_app: Callable[[], None]


class Hud:
    """Left column: counters, playback controls, speed, map and quit."""

    def __init__(self, parent: Any, data: MapData, map_label: str,
                 actions: HudActions) -> None:
        """Build the HUD; call `place` then `refresh` to use it."""
        self.root = Entity(parent=parent,
                           scale=(HUD_SCALE, HUD_SCALE, 1))
        self.buttons: dict[str, TextButton] = {}
        self._shown: dict[str, str] = {}
        self._mid = HUD_WIDTH / 2
        panel(self.root, self._mid, -0.04, HUD_WIDTH, 1.0)
        label(self.root, "FLY-IN", self._mid, 0.415, 1.9, theme.INK)
        self._left = self._stat("DRONES LEFT", 0.33)
        self._done = self._stat("DELIVERED", 0.25)
        self._status = self._stat("STATUS", 0.17)
        self._check = self._stat("OUTPUT", 0.09)
        self._build_controls(actions, map_label)
        self._build_legend(data)
        self._button("quit", "QUIT", self._mid, -0.50, 0.14, 0.05,
                     actions.quit_app)

    def _stat(self, title: str, y: float) -> Any:
        """Title with its value under it (the value label is returned)."""
        label(self.root, title, self._mid, y, 0.75, theme.LABEL)
        return label(self.root, "", self._mid, y - 0.032, 1.0,
                     theme.VALUE)

    def _build_controls(self, actions: HudActions, map_label: str) -> None:
        """Create PLAY / PAUSE / RESTART, the speed row and the MAP button."""
        mid = self._mid
        add = self._button
        add("play", "PLAY", mid, -0.005, 0.30, 0.048, actions.play)
        add("pause", "PAUSE", mid, -0.065, 0.30, 0.048, actions.pause)
        add("restart", "RESTART", mid, -0.125, 0.30, 0.048,
            actions.restart)
        label(self.root, "SPEED", mid, -0.185, 0.75, theme.LABEL)
        add("slower", "-", mid - 0.115, -0.235, 0.07, 0.045,
            actions.slower, 1.4)
        self._speed = label(self.root, "1x", mid, -0.235, 1.0,
                            theme.VALUE)
        add("faster", "+", mid + 0.115, -0.235, 0.07, 0.045,
            actions.faster, 1.4)
        map_text = f"MAP: {map_label}"
        add("map", map_text, mid, -0.30, 0.34, 0.05, actions.back,
            fit_size(map_text, 1.0, 0.27))

    def _button(self, key: str, text: str, x: float, y: float,
                width: float, height: float, action: Callable[[], None],
                size: float = 1.0) -> None:
        """Create a button and remember it under `key`."""
        self.buttons[key] = TextButton(self.root, text, x, y, width,
                                       height, action, size)

    def _build_legend(self, data: MapData) -> None:
        """List only the zone kinds that exist on this map."""
        present = {z.zone_type for z in data.zones.values()}
        present |= {"start", "end"}
        kinds = [item for item in LEGEND if item[0] in present]
        for index, (kind, text) in enumerate(kinds):
            col, row = divmod(index, 3)
            x = 0.05 + col * 0.18
            y = -0.365 - row * 0.038
            block(self.root, x, y, 0.028, 0.028, theme.ZONE_FILL[kind])
            label(self.root, text, x + 0.026, y, 0.68, theme.LABEL,
                  origin=(-0.5, 0))

    def place(self, aspect: float) -> None:
        """Anchor the HUD to the left edge of the window."""
        self.root.position = (-aspect / 2 + 0.02, 0, 0)

    def _set(self, key: str, widget: Any, value: str) -> bool:
        """Write a text only when it changed; tell whether it did."""
        if self._shown.get(key) == value:
            return False
        self._shown[key] = value
        widget.text = value
        return True

    def refresh(self, controller: PlaybackController, state: TurnState,
                result: SimulationResult) -> None:
        """Show the real simulation numbers (only what changed)."""
        total = result.data.nb_drones
        self._set("left", self._left, f"{total - state.delivered:02d}")
        self._set("done", self._done, f"{state.delivered:02d}")
        self._set("status", self._status, controller.status.value)
        self._set("speed", self._speed, controller.speed_label)
        changed = self._set("check", self._check,
                            "VALID" if result.valid else "INVALID")
        if changed:
            self._check.color = tint(
                theme.VALUE if result.valid else theme.WARN)
