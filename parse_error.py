"""Define the error raised for an invalid map line."""


class ParseError(ValueError):
    """Parsing error that reports its line number."""

    def __init__(self, line_number: int, cause: str) -> None:
        """Build the message and retain structured error details."""
        self.line_number = line_number
        self.cause = cause
        super().__init__(f"Line {line_number}: {cause}")
