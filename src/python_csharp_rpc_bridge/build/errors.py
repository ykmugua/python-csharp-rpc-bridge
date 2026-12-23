from __future__ import annotations

from pathlib import Path
from typing import Any


def _byte_offset_to_char(source_line: str, byte_offset: int | None) -> int | None:
    if byte_offset is None:
        return None
    encoded = source_line.encode("utf-8")
    return len(encoded[: max(0, byte_offset)].decode("utf-8", errors="ignore"))


def _pointer_text(source_line: str, start_index: int, width: int) -> str:
    prefix = source_line[:start_index].expandtabs(4)
    selected = source_line[start_index : start_index + max(1, width)].expandtabs(4)
    return " " * len(prefix) + "^" * max(1, len(selected))


class ScanError(ValueError):
    """Raised when a business module is outside the supported interface."""

    def __init__(
        self,
        message: str,
        *,
        node: Any | None = None,
        path: str | Path | None = None,
        line: int | None = None,
        column: int | None = None,
        end_line: int | None = None,
        end_column: int | None = None,
        source_text: str | None = None,
    ) -> None:
        self.message = message
        self.node = node
        self.path = Path(path).resolve() if path is not None else None
        self.line = line
        self.column = column
        self.end_line = end_line
        self.end_column = end_column
        self.source_text = source_text
        super().__init__(message)

    def attach_source(self, path: str | Path, source_text: str) -> "ScanError":
        if self.path is None:
            self.path = Path(path).resolve()
        if self.source_text is None:
            self.source_text = source_text
        return self

    def _source_lines(self) -> list[str] | None:
        if self.source_text is not None:
            return self.source_text.splitlines()
        if self.path is not None:
            try:
                return self.path.read_text(encoding="utf-8").splitlines()
            except OSError:
                return None
        return None

    def format(self) -> str:
        lines = self._source_lines()
        line_no = self.line
        column = self.column
        end_line = self.end_line
        end_column = self.end_column

        if line_no is None and self.node is not None:
            line_no = getattr(self.node, "lineno", None)
            start_offset = getattr(self.node, "col_offset", None)
            end_line = getattr(self.node, "end_lineno", None)
            end_offset = getattr(self.node, "end_col_offset", None)
            source_line = lines[line_no - 1] if lines and line_no and 1 <= line_no <= len(lines) else None
            end_source_line = lines[end_line - 1] if lines and end_line and 1 <= end_line <= len(lines) else None
            if start_offset is not None:
                char_offset = (
                    _byte_offset_to_char(source_line, start_offset)
                    if source_line is not None
                    else start_offset
                )
                column = (char_offset or 0) + 1
            if end_offset is not None:
                char_end = (
                    _byte_offset_to_char(end_source_line, end_offset)
                    if end_source_line is not None
                    else end_offset
                )
                end_column = (char_end or 0) + 1

        location = str(self.path or "<unknown>")
        if line_no is not None:
            location += f":{line_no}:{column or 1}"
        header = f"Scan error: {location}"
        if line_no is None or not lines or not (1 <= line_no <= len(lines)):
            return f"{header}\n{self.message}"

        source_line = lines[line_no - 1]
        width = len(str(line_no))
        gutter = "  "
        if end_line in (None, line_no) and end_column is not None:
            pointer_width = max(1, end_column - (column or 1))
        elif end_line not in (None, line_no):
            pointer_width = max(1, len(source_line) - ((column or 1) - 1))
        else:
            pointer_width = 1
        pointer = _pointer_text(source_line, (column or 1) - 1, pointer_width)
        return (
            f"{header}\n"
            f"{gutter}{line_no:>{width}} | {source_line}\n"
            f"{gutter}{' ' * width} | {pointer}\n"
            f"{self.message}"
        )

    def __str__(self) -> str:
        return self.format()
