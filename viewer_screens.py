"""Screens: common behavior, main menu and simulation replay."""

import textwrap
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ursina import Entity, camera, destroy, window

import viewer_theme as theme
from app import Solution
from viewer_catalog import DroneSkin, MapEntry
from viewer_draw import Caption, Draw, Selector, TextButton
from viewer_entities import DroneView, NetworkView, View
from viewer_hud import HUD_SPAN, Hud, TimelineBar
from viewer_layout import Geometry, Rect
from viewer_motion import Easing, PlaybackController, PlaybackStatus

if TYPE_CHECKING:
    from viewer_app import ViewerApp

RESIZE_DELAY = 0.15
ACTIVE_FPS = 60
IDLE_FPS = 30
IDLE_DELAY = 5.0

CARD_WIDTH = 0.58
CARD_HEIGHT = 0.90
CARD_SCALE = 0.6
MAX_MESSAGE = 70
SIMULATION_TIME_LIMIT = 30.0  # seconds, so a huge map cannot freeze the window
SPRITE_Y = -0.175
PREVIEW_DELAY = 0.15
MAP_POLL_INTERVAL = 0.25

BAR_HEIGHT = 0.075
BAR_MARGIN = 0.025
MAP_TOP = 0.46
ZOOM_STEP = 1.1
PAN_STEP = 0.06
PAN_KEYS = {"a": (-1, 0), "d": (1, 0), "w": (0, 1), "s": (0, -1)}


class Screen(ABC):
    """A full-window screen drawn under camera.ui."""

    def __init__(self, host: "ViewerApp") -> None:
        """Create the root entity; call `show` to draw."""
        self.host = host
        self.root = Entity(parent=camera.ui)
        self._built_aspect = 0.0
        self._waited = 0.0
        self._idle = 0.0
        self._rebuild_requested = False

    @abstractmethod
    def build(self, aspect: float) -> None:
        """Create every entity for a window of this aspect ratio."""

    def show(self) -> None:
        """Draw the screen for the current window size."""
        self._rebuild(window.aspect_ratio)

    def request_rebuild(self) -> None:
        """Rebuild on the next frame (never inside an Ursina callback)."""
        self._rebuild_requested = True

    def wake(self) -> None:
        """Note a user action: back to the full frame rate."""
        self._idle = 0.0

    def pace(self, dt: float, busy: bool) -> None:
        """Run at ACTIVE_FPS, or IDLE_FPS after IDLE_DELAY of rest."""
        self._idle = 0.0 if busy else self._idle + dt
        self.host.set_frame_rate(
            IDLE_FPS if self._idle >= IDLE_DELAY else ACTIVE_FPS)

    def update(self, dt: float) -> None:
        """Rebuild when asked, or once the window size stopped changing."""
        aspect = window.aspect_ratio
        if self._rebuild_requested:
            self._rebuild(aspect)
        elif abs(aspect - self._built_aspect) < 1e-3:
            self._waited = 0.0
        else:
            self._waited += dt
            if self._waited >= RESIZE_DELAY:
                self._rebuild(aspect)

    def on_key(self, key: str) -> None:
        """Handle a key press (nothing by default)."""

    def close(self) -> None:
        """Remove the screen."""
        destroy(self.root)

    def _rebuild(self, aspect: float) -> None:
        """Clear the screen and build it again."""
        for child in list(self.root.children):
            destroy(child)
        self._built_aspect = aspect
        self._waited = 0.0
        self._idle = 0.0
        self._rebuild_requested = False
        self.build(aspect)


class MenuScreen(Screen):
    """Browse the real map files and the drone sprites, then play."""

    _maps: Selector
    _skins: Selector
    _info: Caption
    _play: TextButton
    _sprite: DroneView
    _area: Rect

    def __init__(self, host: "ViewerApp", message: str = "") -> None:
        """Remember an optional message to show over the preview."""
        super().__init__(host)
        self._message = message
        self._preview: NetworkView | None = None
        self._error: Any = None
        self._intro = True
        self._clock = 0.0
        self._due: float | None = None
        self._due_animate = False
        self._poll = 0.0
        self._signature = self._file_signature()

    def build(self, aspect: float) -> None:
        """Draw the card (texts, selectors, buttons) and the preview."""
        session = self.host.session
        self._preview = self._error = self._due = None
        self._poll = 0.0
        scale = CARD_SCALE * min(1.0, max(0.78, aspect / 1.5))
        cx = -aspect / 2 + 0.04 + CARD_WIDTH * scale / 2
        card = Entity(parent=self.root, position=(cx, 0, 0),
                      scale=(scale, scale, 1))
        Draw.panel(card, 0, 0, CARD_WIDTH, CARD_HEIGHT)
        Draw.label(card, "FLY-IN", 0, 0.35, 2.6, theme.INK)
        Draw.label(card, "MAP", 0, 0.19, 0.9, theme.LABEL)
        self._maps = Selector(card, 0, 0.15, 0.46,
                              lambda: self._browse_map(-1),
                              lambda: self._browse_map(1))
        self._info = Caption(card, "", 0, 0.085, 0.7, theme.VALUE)
        Draw.label(card, "DRONE", 0, -0.025, 0.9, theme.LABEL)
        self._skins = Selector(card, 0, -0.075, 0.46,
                               lambda: self._browse_skin(-1),
                               lambda: self._browse_skin(1))
        self._sprite = DroneView(card, session.texture(session.skin),
                                 session.skin.aspect, 0.12)
        self._sprite.apply(0, SPRITE_Y, True)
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
        """Animate the sprite and the preview, poll the map file."""
        self._clock += dt
        self._poll += dt
        if self._poll >= MAP_POLL_INTERVAL:
            self._poll = 0.0
            if self._due is None and (
                    self._file_signature() != self._signature):
                self._reload()
        lift = Easing.hover(self._clock, 0.0, 0.006) + 0.006
        self._sprite.apply(0, SPRITE_Y, True, lift=lift)
        if self._due is not None:
            self._due -= dt
            if self._due <= 0:
                self._due = None
                self._reload(self._due_animate)
        if self._preview is not None:
            self._preview.update(dt)
        self.pace(dt, False)
        super().update(dt)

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
        if key in actions:
            actions[key]()

    def _file_signature(self) -> tuple[str, int | None, int | None] | None:
        """Path, mtime and size of the selected map file."""
        entry = self.host.session.entry
        if entry is None:
            return None
        try:
            stat = entry.path.stat()
        except OSError:
            return str(entry.path), None, None
        return str(entry.path), stat.st_mtime_ns, stat.st_size

    def _reload(self, animate: bool = True) -> None:
        """Reparse the map files and refresh the selected preview."""
        self.host.session.reload_maps()
        self._message = ""
        self._signature = self._file_signature()
        self._refresh(animate)

    def _browse_map(self, delta: int) -> None:
        """Select another map (the preview is rebuilt after a pause)."""
        self.host.session.move_map(delta)
        self._message = ""
        self._refresh(True, PREVIEW_DELAY)

    def _browse_skin(self, delta: int) -> None:
        """Select another drone sprite."""
        self.host.session.move_skin(delta)
        self._update_texts()

    def _refresh(self, animate: bool, delay: float = 0.0) -> None:
        """Update the texts, then redraw the preview now or after `delay`."""
        self._update_texts()
        if self._preview is not None:
            self._preview.destroy()
            self._preview = None
        if delay > 0:
            self._due, self._due_animate = delay, animate
            return
        self._due = None
        entry = self.host.session.entry
        if not self._message and entry is not None and entry.data is not None:
            self._preview = NetworkView(self.root, entry.data, self._area,
                                        intro=animate)

    def _update_texts(self) -> None:
        """Show the selected map and skin, and the map state."""
        session = self.host.session
        entry = session.entry
        name = "NO MAP FOUND" if entry is None else entry.label
        self._maps.value.entity.scale = Geometry.fit_text(name, 1.2, 0.36)
        self._maps.value.set(name)
        self._skins.value.set(session.skin.name)
        self._sprite.set_texture(session.texture(session.skin))
        valid = entry is not None and entry.valid
        if entry is None:
            text = "ADD MAP FILES TO THE maps FOLDER"
        else:
            text = entry.summary() if valid else ""
        self._info.set(text)
        self._info.entity.scale = Geometry.fit_text(text, 0.75, 0.52)
        self._info.entity.color = Draw.tint(
            theme.VALUE if valid else theme.WARN)
        self._show_error(entry)
        self._play.set_enabled(valid)

    def _show_error(self, entry: MapEntry | None) -> None:
        """Show a parsing or simulation error over the preview."""
        if self._error is not None:
            destroy(self._error)
            self._error = None
        if self._message:
            title = "ERROR"
            message = self._message.removeprefix("ERROR: ").strip()
        elif entry is not None and entry.error is not None:
            title, message = "MAP ERROR", entry.error
        else:
            return
        width = min(0.78, self._area.width * 0.86)
        box = self._error = Entity(
            parent=self.root, position=(self._area.cx, self._area.cy, 0))
        Draw.panel(box, 0, 0, width, 0.22)
        Draw.label(box, title, 0, 0.065,
                   Geometry.fit_text(title, 0.9, max(width - 0.04, 0.1)),
                   theme.WARN)
        lines = textwrap.wrap(message, width=48, max_lines=3,
                              placeholder="...")
        size = Geometry.fit_text(max(lines, key=len, default=""), 0.68,
                                 max(width - 0.06, 0.1))
        Draw.label(box, "\n".join(lines), 0, -0.02, size, theme.WARN)

    def _start(self) -> None:
        """Run the backend on the selected map and open the simulation."""
        entry = self.host.session.entry
        if entry is None or not entry.valid:
            return
        try:
            result = Solution.solve(
                str(entry.path), SIMULATION_TIME_LIMIT)
        except (OSError, ValueError) as error:
            self._message = f"ERROR: {error}"[:MAX_MESSAGE]
            self._refresh(False)
            return
        self.host.open_simulation(result)


class SimulationScreen(Screen):
    """Replay a backend result turn by turn."""

    _network: NetworkView
    _hud: Hud
    _bar: TimelineBar

    def __init__(self, host: "ViewerApp", map_label: str, skin: DroneSkin,
                 result: Solution) -> None:
        """Start playing the result right away."""
        super().__init__(host)
        self._label = map_label
        self._skin = skin
        self._result = result
        self._controller = PlaybackController(result.total_turns)
        self._controller.play()
        self._view = View()
        self._intro = True

    def build(self, aspect: float) -> None:
        """Draw the HUD on the left, the network and the bar on the right."""
        left = -aspect / 2 + 0.02 + HUD_SPAN + 0.04
        right = aspect / 2 - 0.03
        width = max(right - left, 0.3)
        centre = (left + right) / 2
        bar_cy = -0.5 + BAR_MARGIN + BAR_HEIGHT / 2
        map_bottom = bar_cy + BAR_HEIGHT / 2 + 0.02
        area = Rect(centre, (MAP_TOP + map_bottom) / 2, width,
                    MAP_TOP - map_bottom)
        texture = self.host.session.texture(self._skin)
        self._network = NetworkView(self.root, self._result.data, area,
                                    self._skin, texture, self._intro,
                                    self._view)
        self._intro = False
        control = self._controller
        self._hud = Hud(self.root, aspect, self._result, self._label, {
            "play": lambda: self._do(control.play),
            "pause": lambda: self._do(control.pause),
            "restart": self._restart,
            "slower": lambda: self._do(control.slower),
            "faster": lambda: self._do(control.faster),
            "map": self.host.open_menu,
            "quit": self.host.quit,
        })
        self._bar = TimelineBar(self.root,
                                Rect(centre, bar_cy, width, BAR_HEIGHT),
                                control.total_turns)
        self._refresh()

    def update(self, dt: float) -> None:
        """Advance the playback, then handle window resizing."""
        if self._controller.tick(dt):
            self._refresh(animate=True)
        self._network.update(dt)
        playing = self._controller.status is PlaybackStatus.PLAYING
        self.pace(dt, playing)
        if playing:
            self._sync_bar()
        super().update(dt)

    def on_key(self, key: str) -> None:
        """Keyboard shortcuts mirroring the buttons."""
        control = self._controller
        if key in ("scroll up", "=", "+", "plus"):
            self._network.zoom_by(ZOOM_STEP)
        elif key in ("scroll down", "-", "minus"):
            self._network.zoom_by(1 / ZOOM_STEP)
        elif key in PAN_KEYS:
            dx, dy = PAN_KEYS[key]
            self._network.pan_by(dx * PAN_STEP, dy * PAN_STEP)
        elif key == "escape":
            self.host.open_menu()
        elif key == "r":
            self._restart()
        elif key in ("left arrow", "right arrow"):
            control.step(-1 if key == "left arrow" else 1)
            self._refresh(animate=True)
        elif key == "space":
            self._do(control.toggle)
        elif key == "up arrow":
            self._do(control.faster)
        elif key == "down arrow":
            self._do(control.slower)

    def _do(self, action: Callable[[], None]) -> None:
        """Run a playback action, then show its effect."""
        action()
        self._refresh()

    def _restart(self) -> None:
        """Replay the same (deterministic) result from turn 0."""
        self._controller.restart()
        self._intro = True
        self.request_rebuild()

    def _sync_bar(self) -> None:
        """Move the progress bar to the current turn."""
        self._bar.update(self._controller.turn, self._controller.fraction)

    def _refresh(self, animate: bool = False) -> None:
        """Show the current turn from the real timeline.

        With `animate`, drones fly to their new place within the time one
        turn stays on screen; otherwise they jump there.
        """
        control = self._controller
        state = self._result.states[control.turn]
        duration = max(0.06, control.turn_seconds * 0.75) if animate else 0.0
        self._network.show_state(state, duration)
        self._sync_bar()
        self._hud.refresh(control, state)
        self._hud.buttons["play"].set_active(
            control.status is PlaybackStatus.PLAYING)
        self._hud.buttons["pause"].set_active(
            control.status is PlaybackStatus.PAUSED)