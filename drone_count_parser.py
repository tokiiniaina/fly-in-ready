"""Parse the number of drones declaration."""

import re

from parse_error import ParseError


class DroneCountParser:
    """Recognize and parse 'nb_drones: <positive_integer up to 100>'."""

    KEY = "nb_drones"
    MAX_DRONES = 100

    def is_declaration(self, line: str) -> bool:
        """Recognize the drone-count key with optional colon whitespace."""
        return ":" in line and line.split(":", 1)[0].strip() == self.KEY

    def parse(self, line: str, line_number: int) -> int:
        """Parse a 'nb_drones: <positive_integer>' declaration."""
        value = line.split(":", 1)[1].strip()

        if re.fullmatch(r"[0-9]+", value) is None:
            raise ParseError(
                line_number, "number of drones must be an integer")

        nb_drones = int(value)
        if nb_drones <= 0:
            raise ParseError(line_number, "number of drones must be positive")
        if nb_drones > self.MAX_DRONES:
            raise ParseError(
                line_number,
                f"number of drones must not exceed {self.MAX_DRONES}",
            )
        return nb_drones
