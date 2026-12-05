"""Define the error raised for an invalid map line."""


class ParseError(ValueError):
    """Parsing error that reports its line number."""

    def __init__(self, line_number: int, cause: str) -> None:
        """Build the message and retain structured error details."""
        self.line_number = line_number
        self.cause = cause
        super().__init__(f"Line {line_number}: {cause}")


def positive_int(value: str, name: str, line_number: int) -> int:
    """Convert a text to a positive integer or raise ParseError."""
    if not (value.isascii() and value.isdigit()) or int(value) <= 0:
        raise ParseError(line_number, f"{name} must be a positive integer")
    return int(value)
