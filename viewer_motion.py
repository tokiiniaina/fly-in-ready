"""Animation and playback: easing, drone motion, turn player.

Nothing here knows Ursina. Positions are in camera.ui units and time in
seconds. Animations only change how backend moves are *shown*; they never
decide where a drone is.
"""

import math
from dataclasses import dataclass
from enum import Enum

from viewer_layout import Geometry

REVEAL_TIME = 0.35
APPEAR_TIME = 0.3
LAND_TIME = 0.22
EPSILON = 1e-9
SPEEDS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
DEFAULT_SPEED_INDEX = 2
TURN_SECONDS = 1.0


class Easing:
    """Curves that map progress t in [0, 1] to a shape factor."""

    @staticmethod
    def clamp01(value: float) -> float:
        """Limit a value to [0, 1]."""
        return Geometry.clamp(value, 0.0, 1.0)

    @staticmethod
    def out_cubic(t: float) -> float:
        """Fast start, soft stop."""
        return 1.0 - (1.0 - Easing.clamp01(t)) ** 3

    @staticmethod
    def in_out_cubic(t: float) -> float:
        """Soft start and soft stop (drone flights)."""
        t = Easing.clamp01(t)
        if t < 0.5:
            return 4.0 * t ** 3
        return 1.0 - (-2.0 * t + 2.0) ** 3 / 2.0

    @staticmethod
    def out_back(t: float, overshoot: float = 1.70158) -> float:
        """Reach the end with a small overshoot (pop effect)."""
        t = Easing.clamp01(t)
        return (1.0 + (overshoot + 1.0) * (t - 1.0) ** 3
                + overshoot * (t - 1.0) ** 2)

    @staticmethod
    def bump(elapsed: float, duration: float, amplitude: float) -> float:
        """Scale factor: 1, up to 1 + amplitude, back to 1."""
        if duration <= 0 or elapsed < 0 or elapsed > duration:
            return 1.0
        return 1.0 + amplitude * math.sin(math.pi * elapsed / duration)

    @staticmethod
    def hover(clock: float, phase: float, amplitude: float,
              rate: float = 2.4) -> float:
        """Vertical offset of a floating drone."""
        return amplitude * math.sin(clock * rate + phase)


@dataclass(frozen=True)
class DroneTarget:
    """Where a drone must be shown, and whether it is shown."""

    x: float
    y: float
    visible: bool


@dataclass(frozen=True)
class DroneSample:
    """What to draw for one drone at this instant."""

    x: float
    y: float
    visible: bool
    scale_x: float
    scale_y: float


@dataclass
class _Track:
    """Motion state of one drone (starts at its target)."""

    target: DroneTarget
    x: float = 0.0
    y: float = 0.0
    visible: bool = True
    from_x: float = 0.0
    from_y: float = 0.0
    start_at: float = 0.0
    duration: float = 0.0
    moving: bool = False
    hide_at_end: bool = False
    appeared_at: float | None = None
    landed_at: float | None = None

    def __post_init__(self) -> None:
        """Start already at the target."""
        self.x, self.y = self.target.x, self.target.y
        self.visible = self.target.visible

    def progress(self, clock: float) -> float:
        """Progress (0 to 1) of the current flight."""
        return Easing.clamp01((clock - self.start_at) / self.duration)


class DroneAnimator:
    """Smoothly move drones between the targets given by the viewer."""

    def __init__(self) -> None:
        """Start with no drone."""
        self.clock = 0.0
        self._tracks: dict[int, _Track] = {}

    def go(self, targets: dict[int, DroneTarget], duration: float,
           appear_delay: float | None = None) -> None:
        """Send every drone to its target.

        With `duration` <= 0 drones jump there. `appear_delay` makes the
        drones created by this call pop in after that many seconds.
        """
        order = 0
        for drone_id in sorted(targets):
            target = targets[drone_id]
            track = self._tracks.get(drone_id)
            if track is None:
                track = self._tracks[drone_id] = _Track(target)
                if appear_delay is not None and target.visible:
                    track.appeared_at = self.clock + appear_delay
            elif not self._same(track.target, target):
                self._retarget(track, target, duration,
                               duration * 0.05 * (order % 6))
                order += 1

    def _retarget(self, track: _Track, target: DroneTarget,
                  duration: float, delay: float) -> None:
        """Start a flight from the current position to a new target."""
        if target.visible and not track.target.visible:
            track.visible = True
            track.appeared_at = self.clock + delay
        track.target = target
        track.from_x, track.from_y = track.x, track.y
        track.hide_at_end = not target.visible
        if duration <= 0:
            track.x, track.y = target.x, target.y
            track.moving = False
            track.visible = target.visible
            return
        track.start_at = self.clock + delay
        track.duration = max(duration - delay, 0.02)
        track.moving = True

    @staticmethod
    def _same(a: DroneTarget, b: DroneTarget) -> bool:
        """Tell whether two targets are the same place."""
        return (a.visible == b.visible and abs(a.x - b.x) < EPSILON
                and abs(a.y - b.y) < EPSILON)

    def tick(self, dt: float) -> None:
        """Advance the clock and every flight."""
        self.clock += dt
        for track in self._tracks.values():
            if not track.moving:
                continue
            progress = track.progress(self.clock)
            eased = Easing.in_out_cubic(progress)
            track.x = track.from_x + (track.target.x - track.from_x) * eased
            track.y = track.from_y + (track.target.y - track.from_y) * eased
            if progress >= 1.0:
                track.moving = False
                track.landed_at = self.clock
                track.visible = track.visible and not track.hide_at_end

    def sample(self, drone_id: int) -> DroneSample:
        """Return what to draw for a drone now."""
        track = self._tracks[drone_id]
        scale_x = scale_y = 1.0
        visible = track.visible
        if track.appeared_at is not None:
            age = self.clock - track.appeared_at
            visible = visible and age >= 0
            scale_x = scale_y = max(Easing.out_back(age / APPEAR_TIME),
                                    EPSILON)
        if track.moving:
            wave = math.sin(math.pi * track.progress(self.clock))
            scale_x *= 1.0 + 0.07 * wave
            scale_y *= 1.0 - 0.05 * wave
        elif track.landed_at is not None:
            land = Easing.bump(self.clock - track.landed_at, LAND_TIME,
                               0.10)
            scale_x *= land
            scale_y *= land
        return DroneSample(track.x, track.y, visible, scale_x, scale_y)


class PlaybackStatus(Enum):
    """What the HUD shows as the simulation status."""

    READY = "READY"
    PLAYING = "PLAYING"
    PAUSED = "PAUSED"
    FINISHED = "FINISHED"


class PlaybackController:
    """Walk through the turns of a timeline.

    Speed only changes how long a turn stays on screen, never the result.
    """

    def __init__(self, total_turns: int) -> None:
        """Start at turn 0, not playing."""
        self.total_turns = total_turns
        self.turn = 0
        self.speed_index = DEFAULT_SPEED_INDEX
        self._playing = False
        self._started = False
        self._elapsed = 0.0

    @property
    def speed(self) -> float:
        """Current speed multiplier."""
        return SPEEDS[self.speed_index]

    @property
    def turn_seconds(self) -> float:
        """How long one turn stays on screen at the current speed."""
        return TURN_SECONDS / self.speed

    @property
    def status(self) -> PlaybackStatus:
        """Current status."""
        if self.turn >= self.total_turns and self._started:
            return PlaybackStatus.FINISHED
        if self._playing:
            return PlaybackStatus.PLAYING
        if self._started:
            return PlaybackStatus.PAUSED
        return PlaybackStatus.READY

    @property
    def fraction(self) -> float:
        """Progress through the turns (0 to 1), smooth while playing."""
        if self.total_turns <= 0:
            return 1.0
        extra = min(self._elapsed / TURN_SECONDS, 1.0) if self._playing else 0
        return min((self.turn + extra) / self.total_turns, 1.0)

    def play(self) -> None:
        """Start, resume, or replay from the beginning when finished."""
        if self.turn >= self.total_turns and self._started:
            self.turn = 0
        self._started = True
        self._playing = self.turn < self.total_turns
        self._elapsed = 0.0

    def pause(self) -> None:
        """Stop advancing, keep the current turn."""
        self._playing = False

    def toggle(self) -> None:
        """Pause when playing, play otherwise."""
        if self._playing:
            self.pause()
        else:
            self.play()

    def restart(self) -> None:
        """Go back to turn 0 and play."""
        self.turn = 0
        self._started = False
        self.play()

    def faster(self) -> None:
        """Select the next higher speed."""
        self.speed_index = min(self.speed_index + 1, len(SPEEDS) - 1)

    def slower(self) -> None:
        """Select the next lower speed."""
        self.speed_index = max(self.speed_index - 1, 0)

    def step(self, delta: int) -> None:
        """Move by whole turns and pause."""
        target = max(0, min(self.turn + delta, self.total_turns))
        self._started = self._started or target != self.turn
        self.turn = target
        self._playing = False

    def tick(self, dt: float) -> bool:
        """Advance with the elapsed time; tell if the turn changed."""
        if not self._playing:
            return False
        self._elapsed += dt * self.speed
        changed = False
        while self._elapsed >= TURN_SECONDS and self.turn < self.total_turns:
            self._elapsed -= TURN_SECONDS
            self.turn += 1
            changed = True
        if self.turn >= self.total_turns:
            self._playing = False
        return changed
