"""Parse failures shared by every language adapter."""

from __future__ import annotations


class SourceParseError(ValueError):
    """Incomplete analysis must not be reported as a clean scan."""

    language_label = "Source"

    def __init__(self, path: str, line: int, column: int):
        self.path, self.line, self.column = path, line, column
        super().__init__(f"{path}:{line}: {self.language_label} parse failed; scan incomplete")
