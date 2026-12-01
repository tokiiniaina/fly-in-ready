"""A drone sprite."""

from typing import Any

from ursina import Entity

import viewer_theme as theme


class DroneView:
    """One sprite, kept in a pool and driven by the animator."""

    def __init__(self, parent: Any, drone_id: int, texture: Any,
                 aspect: float, height: float) -> None:
        """Create a hidden sprite that keeps the image aspect ratio."""
        self.drone_id = drone_id
        self._width = height * aspect
        self._height = height
        self.entity = Entity(
            parent=parent, model="quad", texture=texture,
            scale=(self._width, self._height),
            position=(0, 0, theme.Z_DRONE), enabled=False)

    def apply(self, x: float, y: float, visible: bool,
              scale_x: float = 1.0, scale_y: float = 1.0,
              lift: float = 0.0) -> None:
        """Draw the sprite at (x, y), floating `lift` above it."""
        self.entity.position = (x, y + lift, theme.Z_DRONE)
        self.entity.scale = (self._width * scale_x,
                             self._height * scale_y)
        # Toggling `enabled` is costly in Ursina: only when it changes.
        if self.entity.enabled != visible:
            self.entity.enabled = visible

    def place(self, x: float, y: float) -> None:
        """Show the sprite, motionless, at a screen position."""
        self.apply(x, y, True)

    def set_texture(self, texture: Any) -> None:
        """Change the image."""
        self.entity.texture = texture
