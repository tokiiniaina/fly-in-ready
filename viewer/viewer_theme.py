"""Colors and sizes shared by every widget of the viewer."""

import colorsys

# Interface colors.
WHITE = "#ffffff"
BACKGROUND = "#111827"
INK = WHITE
INK_SOFT = "#3d4353"
LABEL = WHITE
VALUE = WHITE
HOVER = WHITE
MUTED = WHITE
WARN = WHITE
TEXT = WHITE
ACCENT = "#35d0e6"
SAND = "#fdbf66"
NEUTRAL_RIM = "#f6e7c8"

# Opaque dark panels used by every menu.
PANEL = BACKGROUND
PANEL_ALPHA = 1.0

ZONE_FILL: dict[str, str] = {
    "normal": "#52b8f2",
    "priority": "#ffb02e",
    "restricted": "#9aa0b4",
    "blocked": "#ef5350",
    "start": "#31c48d",
    "end": "#6c5ce7",
}

ROAD = "#3a4050"
ROAD_DEAD = "#b79a72"
ROAD_OUTLINE = "#252936"

NAMED_COLORS: dict[str, str] = {
    "red": "#e53935",
    "green": "#43a047",
    "blue": "#1e88e5",
    "yellow": "#fdd835",
    "orange": "#fb8c00",
    "purple": "#8e24aa",
    "black": "#212121",
    "brown": "#6d4c41",
    "gray": "#9e9e9e",
    "grey": "#9e9e9e",
    "cyan": "#00bcd4",
    "gold": "#ffc107",
    "maroon": "#800000",
    "darkred": "#8b0000",
    "crimson": "#dc143c",
    "violet": "#9c27b0",
    "magenta": "#e91e8c",
    "lime": "#aeea00",
    "pink": "#f48fb1",
    "white": "#fafafa",
    "teal": "#009688",
    "navy": "#1a237e",
    "silver": "#c0c0c0",
}


def rainbow_color(phase: float) -> str:
    """Return a vivid color from the rainbow at a normalized phase."""
    red, green, blue = colorsys.hsv_to_rgb(phase % 1.0, 0.85, 1.0)
    channels = (round(value * 255) for value in (red, green, blue))
    return "#{:02x}{:02x}{:02x}".format(*channels)


# Z layers of camera.ui: larger z is further from the viewer.
Z_BACKGROUND = 5.0
Z_ROAD = 1.0
Z_ZONE = 0.5
Z_DRONE = 0.0
Z_LABEL = -0.2


def map_color(word: str) -> str | None:
    """Return the hex color of a map color word, None if unknown."""
    return NAMED_COLORS.get(word.strip().lower())
