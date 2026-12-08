"""Ursina application: window, background, screen switching."""

import os
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from panda3d.core import ClockObject, loadPrcFileData
from PIL import Image
from ursina import Entity, Texture, Ursina, application, camera, scene, window

import viewer_theme as theme
from viewer_adapter import SimulationResult
from viewer_catalog import DroneCatalog, ViewerSession
from viewer_draw import Draw
from viewer_layout import Geometry
from viewer_screens import ACTIVE_FPS, MenuScreen, Screen, SimulationScreen

MAX_FRAME = 0.1
PROBE_ENV = "FLY_IN_PROBE"


class PerfProbe:
    """Print the frame statistics once per second (opt-in)."""

    def __init__(self) -> None:
        """Start counting."""
        self._frames = 0
        self._busy = 0.0
        self._since = perf_counter()

    def measure(self, work: Callable[[], None]) -> None:
        """Run `work` and record how long it took."""
        start = perf_counter()
        work()
        now = perf_counter()
        self._busy += now - start
        self._frames += 1
        if now - self._since >= 1.0:
            print(f"{self._frames} fps | tick "
                  f"{1000 * self._busy / self._frames:.2f} ms | "
                  f"entities {len(scene.entities)}")
            self._frames, self._busy, self._since = 0, 0.0, now


class Background:
    """The desert picture, scaled to cover the whole window."""

    def __init__(self) -> None:
        """Create the picture and fit it to the window."""
        with Image.open(theme.BACKGROUND_PATH) as image:
            self._aspect = image.width / image.height
        self._applied = 0.0
        self._entity = Entity(parent=camera.ui, model="quad",
                              texture=Texture(theme.BACKGROUND_PATH),
                              z=theme.Z_BACKGROUND)
        self.fit()

    def fit(self) -> None:
        """Rescale for the current window shape (only on change)."""
        aspect = window.aspect_ratio
        if aspect != self._applied:
            self._entity.scale = Geometry.cover(aspect, self._aspect)
            self._applied = aspect


class _Driver(Entity):
    """Receives the Ursina frame and key events for the active screen."""

    def __init__(self, app: "ViewerApp") -> None:
        """Keep the application and start the frame clock."""
        super().__init__()
        self._app = app
        self._last = perf_counter()

    def update(self) -> None:
        """Called by Ursina every frame."""
        now = perf_counter()
        elapsed = min(now - self._last, MAX_FRAME)
        self._last = now
        self._app.tick(elapsed)

    def input(self, key: str) -> None:
        """Called by Ursina for every key and mouse event."""
        self._app.on_key(key)


class ViewerApp:
    """The graphical front end of Fly-in."""

    def __init__(self, start_map: str | None = None) -> None:
        """Optionally open a map directly instead of the menu."""
        self._start_map = start_map
        self._screen: Screen | None = None
        self._pending: Callable[[], Screen] | None = None
        self._background: Background | None = None
        self._frame_rate: int | None = None
        self._probe = PerfProbe() if os.environ.get(PROBE_ENV) else None
        self.session = ViewerSession(skins=[])

    def run(self) -> int:
        """Open the window and run until it is closed.

        Raises:
            FileNotFoundError: If a sprite or the background is missing.
            ValueError: If the map given at start cannot be simulated.
            OSError: If the map given at start cannot be read.
        """
        skins = DroneCatalog().discover()
        if not theme.BACKGROUND_PATH.is_file():
            raise FileNotFoundError(f"missing '{theme.BACKGROUND_PATH}'")
        start = self._start_map
        launch = (None if start is None
                  else (start, SimulationResult.run(start)))
        # The cap is done by the Panda3D clock, not by vsync.
        loadPrcFileData("", "sync-video 0")
        engine = Ursina(title="Fly-in", borderless=False,
                        development_mode=False)
        window.vsync = False
        self.set_frame_rate(ACTIVE_FPS)
        self._configure_window()
        self.session = ViewerSession(skins)
        self.session.reload_maps()
        self._background = Background()
        _Driver(self)
        if launch is None:
            self.open_menu()
        else:
            self.session.select(Path(launch[0]))
            self.open_simulation(launch[1])
        self._apply_pending()
        engine.run()
        return 0

    @staticmethod
    def _configure_window() -> None:
        """Set the window and the 2D orthographic camera."""
        window.exit_button.visible = False
        window.fps_counter.enabled = False
        window.color = Draw.tint(theme.SAND)
        camera.orthographic = True
        camera.fov = 10

    def open_menu(self, message: str = "") -> None:
        """Show the main menu (on the next frame)."""
        self.session.reload_maps()
        self._pending = lambda: MenuScreen(self, message)

    def open_simulation(self, result: SimulationResult) -> None:
        """Show the simulation of a backend result (next frame)."""
        entry = self.session.entry
        if entry is None:
            self.open_menu("ERROR: map not in the catalog")
            return
        skin, label = self.session.skin, entry.label
        self._pending = lambda: SimulationScreen(self, label, skin, result)

    def quit(self) -> None:
        """Close the application."""
        application.quit()

    def set_frame_rate(self, frame_rate: int) -> None:
        """Cap the frame rate with the Panda3D clock (only on change)."""
        if frame_rate != self._frame_rate:
            clock = ClockObject.getGlobalClock()
            clock.setMode(ClockObject.MLimited)
            clock.setFrameRate(frame_rate)
            self._frame_rate = frame_rate

    def tick(self, dt: float) -> None:
        """Do the work of one frame (measured if asked)."""
        if self._probe is None:
            self._tick(dt)
        else:
            self._probe.measure(lambda: self._tick(dt))

    def on_key(self, key: str) -> None:
        """Forward a key press to the active screen."""
        if self._screen is not None:
            self._screen.wake()
            self._screen.on_key(key)

    def _tick(self, dt: float) -> None:
        """Fit the background, switch screens, update the active one."""
        if self._background is not None:
            self._background.fit()
        self._apply_pending()
        if self._screen is not None:
            self._screen.update(dt)

    def _apply_pending(self) -> None:
        """Replace the active screen by the queued one, if any."""
        factory, self._pending = self._pending, None
        if factory is not None:
            if self._screen is not None:
                self._screen.close()
            self._screen = factory()
            self._screen.show()
