"""Ursina helpers: flat shapes, text and clickable controls."""

from collections.abc import Callable
from typing import Any

from ursina import Entity, Mesh, Text, color

import viewer_theme as theme
from viewer_layout import Geometry

FONT = theme.FONT_PATH.as_posix() if theme.FONT_PATH.is_file() else None


class Draw:
    """Draw flat 2D shapes and text in camera.ui."""

    @staticmethod
    def tint(value: str) -> Any:
        """Convert a '#rrggbb' string to an Ursina color."""
        return color.hex(value)

    @staticmethod
    def clean(text: str) -> str:
        """Make a text safe for Ursina (no '<...>' tags, never empty)."""
        return text.replace("<", "(").replace(">", ")") or " "

    @staticmethod
    def mesh(parent: Any, vertices: list[Any], triangles: list[Any],
             fill: str, x: float = 0.0, y: float = 0.0,
             z: float = 0.0) -> Any:
        """Draw a flat mesh."""
        return Entity(parent=parent, position=(x, y, z),
                      model=Mesh(vertices=vertices, triangles=triangles),
                      color=Draw.tint(fill), double_sided=True)

    @staticmethod
    def block(parent: Any, x: float, y: float, width: float, height: float,
              fill: str, z: float = 0.0, angle: float = 0.0) -> Any:
        """Draw a filled rectangle, rotated by `angle` degrees."""
        return Entity(parent=parent, model="quad", color=Draw.tint(fill),
                      position=(x, y, z), scale=(width, height),
                      rotation_z=angle)

    @staticmethod
    def rounded(parent: Any, x: float, y: float, width: float,
                height: float, radius: float, fill: str,
                z: float = 0.0) -> Any:
        """Draw a rounded rectangle as one flat mesh."""
        outline = Geometry.rounded_rect(width, height, radius)
        return Draw.mesh(parent, *Geometry.fan(outline), fill, x, y, z)

    @staticmethod
    def disc(parent: Any, x: float, y: float, diameter: float, fill: str,
             z: float = 0.0) -> Any:
        """Draw a circle as one flat mesh."""
        outline = Geometry.circle(diameter / 2, 20)
        return Draw.mesh(parent, *Geometry.fan(outline), fill, x, y, z)

    @staticmethod
    def panel(parent: Any, x: float, y: float, width: float, height: float,
              z: float = 1.0) -> Any:
        """Draw the dark rounded panel behind the texts."""
        shape = Draw.rounded(parent, x, y, width, height, 0.04,
                             theme.PANEL, z)
        shape.alpha = theme.PANEL_ALPHA
        return shape

    @staticmethod
    def label(parent: Any, text: str, x: float, y: float, size: float,
              fill: str, z: float = theme.Z_LABEL,
              origin: tuple[float, float] = (0, 0)) -> Any:
        """Draw a text line with the viewer font (Ursina's if missing)."""
        options: dict[str, Any] = {"font": FONT} if FONT else {}
        return Text(text=Draw.clean(text), parent=parent,
                    position=(x, y, z), origin=origin, scale=size,
                    color=Draw.tint(fill), **options)


class Caption:
    """A label rewritten only when its text changes (Ursina text is slow)."""

    def __init__(self, parent: Any, text: str, x: float, y: float,
                 size: float, fill: str, z: float = theme.Z_LABEL) -> None:
        """Draw the label; `entity` gives access to scale and color."""
        self.entity = Draw.label(parent, text, x, y, size, fill, z)
        self._text = text

    def set(self, text: str) -> None:
        """Show `text` if it differs from the current one."""
        if text != self._text:
            self._text = text
            self.entity.text = Draw.clean(text)


class Clickable:
    """Invisible click area that recolors the `shape` it covers."""

    def __init__(self, parent: Any, x: float, y: float, width: float,
                 height: float, on_click: Callable[[], None],
                 shape: Any) -> None:
        """Create the click area over an already drawn shape."""
        self._on_click = on_click
        self._shape = shape
        self._painted = theme.INK
        self._active = self._hover = False
        self._enabled = True
        hit = Entity(parent=parent, model="quad", collider="box",
                     color=color.clear, position=(x, y, -0.1),
                     scale=(width, height))
        hit.on_click = self.click
        hit.on_mouse_enter = lambda: self._hovered(True)
        hit.on_mouse_exit = lambda: self._hovered(False)

    def set_active(self, active: bool) -> None:
        """Highlight the control (for example the selected mode)."""
        self._active = active
        self._paint()

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable the control (a disabled one is dimmed)."""
        self._enabled = enabled
        self._paint()

    def click(self) -> None:
        """Trigger the action, as a mouse click would."""
        if self._enabled:
            self._on_click()

    def _hovered(self, hover: bool) -> None:
        """The mouse enters or leaves the click area."""
        self._hover = hover
        self._paint()

    def _paint(self) -> None:
        """Recolor the shape when the state asks for another color."""
        if not self._enabled:
            fill = theme.MUTED
        elif self._hover or self._active:
            fill = theme.HOVER
        else:
            fill = theme.INK
        if fill != self._painted:
            self._painted = fill
            self._shape.color = Draw.tint(fill)


class TextButton(Clickable):
    """A clickable text. It only changes color, it has no background."""

    def __init__(self, parent: Any, text: str, x: float, y: float,
                 width: float, height: float, on_click: Callable[[], None],
                 size: float = 1.0) -> None:
        """Create the text and its click area."""
        super().__init__(parent, x, y, width, height, on_click,
                         Draw.label(parent, text, x, y, size, theme.INK))


class ArrowButton(Clickable):
    """A drawn '<' or '>' (Ursina reads a text '<' as a tag)."""

    def __init__(self, parent: Any, x: float, y: float, direction: int,
                 on_click: Callable[[], None],
                 size: float = 0.022) -> None:
        """Draw the chevron and its click area."""
        vertices, triangles = Geometry.chevron(direction, size, size * 0.38)
        shape = Draw.mesh(parent, vertices, triangles, theme.INK, x, y,
                          theme.Z_LABEL)
        super().__init__(parent, x, y, 0.07, 0.07, on_click, shape)


class Selector:
    """A '< VALUE >' row used to browse a list of choices."""

    def __init__(self, parent: Any, x: float, y: float, width: float,
                 on_previous: Callable[[], None],
                 on_next: Callable[[], None], size: float = 1.2) -> None:
        """Create the two arrows and the value text."""
        ArrowButton(parent, x - width / 2, y, -1, on_previous)
        ArrowButton(parent, x + width / 2, y, 1, on_next)
        self.value = Caption(parent, "", x, y, size, theme.INK)
