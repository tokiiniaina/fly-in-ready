"""Parse the number of drones declaration."""

import re


class DroneCountParser:
    """Recognize and parse 'nb_drones: <positive_integer>'."""

    KEY = "nb_drones"

    def is_declaration(self, line: str) -> bool:
        """Recognize the drone-count key with optional colon whitespace."""
        return ":" in line and line.split(":", 1)[0].strip() == self.KEY

    def parse(self, line: str, line_number: int) -> int:
        """Parse a 'nb_drones: <positive_integer>' declaration."""
        parts = line.split(":", 1)

        if len(parts) != 2 or parts[0].strip() != self.KEY:
            raise ValueError(
                f"Line {line_number}: "
                "expected 'nb_drones: <positive_integer>'"
            )
        value = parts[1].strip()

        if re.fullmatch(r"[0-9]+", value) is None:
            raise ValueError(
                f"Line {line_number}: number of drones must be an integer"
            )

        nb_drones = int(value)
        if nb_drones <= 0:
            raise ValueError(
                f"Line {line_number}: number of drones must be positive"
            )
        return nb_drones
