"""Small Ursina helpers to draw flat 2D shapes and text in camera.ui."""

from functools import lru_cache
from typing import Any

from ursina import Entity, Mesh, Text, color

import viewer_theme as theme
from viewer_geometry import (
    circle_outline,
    fan,
    rounded_rect_outline,
)
from viewer_paths import FONT_PATH


def clean(text: str) -> str:
    """Make a text safe for Ursina.

    Ursina reads '<...>' as a formatting tag and fails on an empty text,
    so angle brackets become parentheses and '' becomes a space.
    """
    text = text.replace("<", "(").replace(">", ")")
    return text if text else " "


def tint(value: str) -> Any:
    """Convert a '#rrggbb' string to an Ursina color."""
    return color.hex(value)


@lru_cache(maxsize=1)
def ui_font() -> str | None:
    """Path of the viewer font, None when the file is not installed."""
    return FONT_PATH.as_posix() if FONT_PATH.is_file() else None


def block(parent: Any, x: float, y: float, width: float, height: float,
          fill: str, z: float = 0.0, angle: float = 0.0) -> Any:
    """Draw a filled rectangle, optionally rotated by `angle` degrees."""
    return Entity(parent=parent, model="quad", color=tint(fill),
                  position=(x, y, z), scale=(width, height),
                  rotation_z=angle)


def rounded_block(parent: Any, x: float, y: float, width: float,
                  height: float, radius: float, fill: str,
                  z: float = 0.0) -> Any:
    """Draw a rounded rectangle as one flat mesh."""
    vertices, triangles = fan(rounded_rect_outline(width, height, radius))
    return Entity(parent=parent, model=Mesh(vertices=vertices,
                                            triangles=triangles),
                  color=tint(fill), double_sided=True,
                  position=(x, y, z))


def panel(parent: Any, x: float, y: float, width: float, height: float,
          z: float = 1.0) -> Any:
    """Draw a translucent blue rounded panel (behind the texts)."""
    shape = rounded_block(parent, x, y, width, height, 0.04,
                          theme.PANEL, z)
    shape.alpha = theme.PANEL_ALPHA
    return shape


def smooth_disc(parent: Any, x: float, y: float, diameter: float,
                fill: str, z: float = 0.0) -> Any:
    """Draw a circle as one flat mesh."""
    vertices, triangles = fan(circle_outline(diameter / 2, 20))
    return Entity(parent=parent, model=Mesh(vertices=vertices,
                                            triangles=triangles),
                  color=tint(fill), double_sided=True,
                  position=(x, y, z))


def label(parent: Any, text: str, x: float, y: float, size: float,
          fill: str, z: float = -0.2,
          origin: tuple[float, float] = (0, 0)) -> Any:
    """Draw a text line with the viewer font (Ursina's if missing)."""
    options: dict[str, Any] = {}
    font = ui_font()
    if font is not None:
        options["font"] = font
    return Text(text=clean(text), parent=parent, position=(x, y, z),
                origin=origin, scale=size, color=tint(fill), **options)
