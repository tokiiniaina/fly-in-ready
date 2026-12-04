"""Parse and validate generic metadata blocks."""

import re

from parse_error import ParseError


class MetadataParser:
    """Parse a bracketed block of unique, allowed ``key=value`` items."""

    ITEM_PATTERN = re.compile(r"[a-z_]+=[^\s=\[\]]+")

    def parse(
        self,
        block: str,
        allowed_keys: set[str],
        line_number: int,
    ) -> dict[str, str]:
        """Return metadata values from a block such as ``[color=blue]``.

        The block must be enclosed in square brackets. Items are separated
        by whitespace, and each item must use the strict ``key=value`` form.
        """
        if not (block.startswith("[") and block.endswith("]")):
            raise ParseError(line_number, "invalid metadata block")

        text = block[1:-1].strip()
        if not text:
            raise ParseError(line_number, "metadata block cannot be empty")

        metadata: dict[str, str] = {}
        for item in text.split():
            if self.ITEM_PATTERN.fullmatch(item) is None:
                raise ParseError(
                    line_number, f"invalid metadata item '{item}'")

            key, value = item.split("=", 1)
            if key in metadata:
                raise ParseError(line_number, f"duplicate metadata '{key}'")
            if key not in allowed_keys:
                raise ParseError(line_number, f"unknown metadata '{key}'")

            metadata[key] = value

        return metadata
