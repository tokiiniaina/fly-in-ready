"""Main menu: choose a map and a drone, then play."""

import textwrap

import viewer_theme as theme
from viewer_animation import hover
from viewer_adapters_simulation_adapter import SimulationAdapter
from viewer_catalog import MapEntry
from viewer_entities_drone import DroneView
from viewer_entities_network import NetworkView
from viewer_layout import Rect, fit_size
from viewer_screens_base import Screen, ScreenHost
from viewer_shapes import clean, label, panel, tint
from viewer_ui_controls import Selector, TextButton
from ursina import Entity, destroy

CARD_WIDTH = 0.58
CARD_HEIGHT = 0.90
CARD_SCALE = 0.6
MAX_ERROR_CHARS = 50
SPRITE_Y = -0.175
# The map preview is rebuilt only after the arrows stay still this long.
PREVIEW_DELAY = 0.15
MAP_POLL_INTERVAL = 0.25


class MenuScreen(Screen):
    """Browse the real map files and the drone sprites."""

    def __init__(self, host: ScreenHost, message: str = "") -> None:
        """Remember an optional message to show under the buttons."""
        super().__init__(host)
        self._message = message
        self._preview: NetworkView | None = None
        self._map_error: Entity | None = None
        self._play: TextButton | None = None
        self._sprite: DroneView | None = None
        self._intro = True
        self._clock = 0.0
        self._due: float | None = None
        self._due_animate = False
        self._map_poll_elapsed = 0.0
        self._map_signature = self._selected_map_signature()

    def build(self, aspect: float) -> None:
        """Draw the texts, the selectors and the map preview."""
        session = self.host.session
        self._preview = None
        self._map_error = None
        self._due = None
        self._map_poll_elapsed = 0.0
        scale = CARD_SCALE * min(1.0, max(0.78, aspect / 1.5))
        cx = -aspect / 2 + 0.04 + CARD_WIDTH * scale / 2
        card = Entity(parent=self.root, position=(cx, 0, 0),
                      scale=(scale, scale, 1))
        panel(card, 0, 0, CARD_WIDTH, CARD_HEIGHT)
        label(card, "FLY-IN", 0, 0.35, 2.6, theme.INK)
        label(card, "MAP", 0, 0.19, 0.9, theme.LABEL)
        self._maps = Selector(card, 0, 0.15, 0.46,
                              lambda: self._browse_map(-1),
                              lambda: self._browse_map(1))
        self._info = label(card, "", 0, 0.085, 0.7, theme.VALUE)
        label(card, "DRONE", 0, -0.025, 0.9, theme.LABEL)
        self._skins = Selector(card, 0, -0.075, 0.46,
                               lambda: self._browse_skin(-1),
                               lambda: self._browse_skin(1))
        self._sprite = DroneView(
            card, 0, session.texture(session.skin), session.skin.aspect,
            0.12)
        self._sprite.place(0, SPRITE_Y)
        self._play = TextButton(card, "PLAY", 0, -0.30, 0.40, 0.085,
                                self._start, 1.7)
        TextButton(card, "QUIT", 0, -0.385, 0.2, 0.06, self.host.quit)
        left = cx + CARD_WIDTH * scale / 2 + 0.04
        right = aspect / 2 - 0.04
        self._area = Rect((left + right) / 2, 0, max(right - left, 0.2),
                          0.88)
        self._refresh(self._intro)
        self._intro = False

    def update(self, dt: float) -> None:
        """Animate the preview and poll the selected map file."""
        self._clock += dt
        self._map_poll_elapsed += dt
        if self._map_poll_elapsed >= MAP_POLL_INTERVAL:
            self._map_poll_elapsed = 0.0
            self._check_map_update()
        if self._sprite is not None:
            lift = hover(self._clock, 0.0, 0.006) + 0.006
            self._sprite.apply(0, SPRITE_Y, True, lift=lift)
        self._update_preview(dt)
        self.pace(dt, False)
        super().update(dt)

    def _update_preview(self, dt: float) -> None:
        """Build the pending preview once the input settled."""
        if self._due is not None:
            self._due -= dt
            if self._due <= 0:
                self._due = None
                self._reload_map_catalog(self._due_animate)
        if self._preview is not None:
            self._preview.update(dt)

    def on_key(self, key: str) -> None:
        """Browse maps and skins, play the selection, or quit."""
        actions = {
            "left arrow": lambda: self._browse_map(-1),
            "right arrow": lambda: self._browse_map(1),
            "up arrow": lambda: self._browse_skin(-1),
            "down arrow": lambda: self._browse_skin(1),
            "enter": self._start,
            "escape": self.host.quit,
        }
        action = actions.get(key)
        if action is not None:
            action()

    def _selected_map_signature(
        self,
    ) -> tuple[str, int | None, int | None] | None:
        """Return a file signature for the selected map, if one exists."""
        entry = self.host.session.entry
        if entry is None:
            return None
        try:
            stat = entry.path.stat()
        except OSError:
            return str(entry.path), None, None
        return str(entry.path), stat.st_mtime_ns, stat.st_size

    def _check_map_update(self) -> None:
        """Reload the selected map when its file changes on disk."""
        signature = self._selected_map_signature()
        if signature == self._map_signature or self._due is not None:
            return
        self._reload_map_catalog()

    def _reload_map_catalog(self, animate: bool = True) -> None:
        """Reparse map files and refresh the selected preview."""
        self.host.reload_maps()
        self._message = ""
        self._map_signature = self._selected_map_signature()
        self._refresh(animate)

    def _browse_map(self, delta: int) -> None:
        """Select another map (the preview is rebuilt after a pause)."""
        self.host.session.move_map(delta)
        self._message = ""
        self._refresh(True, PREVIEW_DELAY)

    def _browse_skin(self, delta: int) -> None:
        """Select another drone sprite."""
        self.host.session.move_skin(delta)
        self._refresh(False, 0.0, redraw=False)

    def _refresh(self, animate: bool, delay: float = 0.0,
                 redraw: bool = True) -> None:
        """Update the texts, the sprite and the preview."""
        session = self.host.session
        entry = session.entry
        skin = session.skin
        name = "NO MAP FOUND" if entry is None else entry.label
        self._maps.value.scale = fit_size(name, 1.2, 0.36)
        self._maps.set_value(name)
        self._skins.set_value(skin.name)
        if self._sprite is not None:
            self._sprite.set_texture(session.texture(skin))
        valid = entry is not None and entry.valid
        if entry is None:
            text = "ADD MAP FILES TO THE maps FOLDER"
        elif not valid:
            text = ""
        else:
            text = entry.summary()
        self._info.text = clean(text)
        self._info.scale = fit_size(text, 0.75, 0.52)
        self._info.color = tint(theme.VALUE if valid else theme.WARN)
        self._show_error_overlay(entry)
        if self._play is not None:
            self._play.set_enabled(valid)
        if not redraw:
            return
        if delay > 0:
            self._clear_preview()
            self._due = delay
            self._due_animate = animate
            return
        self._due = None
        self._draw_preview(entry, animate)

    def _show_error_overlay(self, entry: MapEntry | None) -> None:
        """Show a parsing or simulation error in the selected map preview."""
        if self._map_error is not None:
            destroy(self._map_error)
            self._map_error = None
        if self._message:
            title = "ERROR"
            message = self._message.removeprefix("ERROR: ").strip()
        elif entry is not None and not entry.valid and entry.error is not None:
            title = "MAP ERROR"
            message = entry.error
        else:
            return

        width = min(0.78, self._area.width * 0.86)
        self._map_error = Entity(
            parent=self.root,
            position=(self._area.cx, self._area.cy, 0),
        )
        panel(self._map_error, 0, 0, width, 0.22)
        title_size = fit_size(title, 0.9, max(width - 0.04, 0.1))
        label(self._map_error, title, 0, 0.065,
              title_size, theme.WARN)
        lines = textwrap.wrap(
            message, width=48, max_lines=3, placeholder="...")
        body = "\n".join(lines)
        size = fit_size(max(lines, key=len, default=""),
                        0.68, max(width - 0.06, 0.1))
        label(self._map_error, body, 0, -0.02, size, theme.WARN)

    def _clear_preview(self) -> None:
        """Remove the current preview, if any."""
        if self._preview is not None:
            self._preview.destroy()
            self._preview = None

    def _draw_preview(self, entry: MapEntry | None,
                      animate: bool) -> None:
        """Draw the selected map WITHOUT drones (zones pop in)."""
        self._clear_preview()
        if (not self._message and entry is not None
                and entry.data is not None):
            self._preview = NetworkView(self.root, entry.data, self._area,
                                        intro=animate)

    def _start(self) -> None:
        """Run the backend on the selected map and open the simulation."""
        entry = self.host.session.entry
        if entry is None or not entry.valid:
            return
        try:
            result = SimulationAdapter().run(str(entry.path))
        except (OSError, ValueError) as error:
            self._message = f"ERROR: {error}"[:MAX_ERROR_CHARS + 20]
            self._refresh(False)
            return
        self.host.open_simulation(result)
