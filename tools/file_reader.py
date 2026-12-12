from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utility import format_path, resolve_linked_project_path
from .validate import validate_file_path, validate_line_range


@dataclass(frozen=True, slots=True)
class _FileReadResult:
    path: Path
    limits: dict[str, Any]
    content_lines: tuple[str, ...]
    first_line_number: int
    is_linked: bool
    limit_reached: bool


class FileReader:
    @staticmethod
    def _format_limits(start_line: int, end_line: int | None) -> dict[str, Any]:
        return {
            name: value
            for name, value in (
                ("start_line", start_line if start_line != 1 else None),
                ("end_line", end_line),
            )
            if value is not None
        }

    @classmethod
    def _read(
        cls, path: Path, start_line: int, end_line: int | None, encoding: str
    ) -> _FileReadResult:
        validate_line_range(start_line=start_line, end_line=end_line)

        resolved_path, is_linked = resolve_linked_project_path(path, allow_external_link=True)
        validate_file_path(resolved_path)

        with resolved_path.open(mode="r", encoding=encoding, errors="strict", newline="") as file:
            lines = file.read().splitlines(keepends=True)

        selected_lines = lines[start_line - 1 : end_line]
        return _FileReadResult(
            path=path,
            limits=cls._format_limits(start_line=start_line, end_line=end_line),
            content_lines=tuple(selected_lines),
            first_line_number=start_line,
            is_linked=is_linked,
            limit_reached=end_line is not None and len(lines) > end_line,
        )

    @staticmethod
    def _format_result(result: _FileReadResult) -> str:
        formatted_header = format_path(result.path, is_linked=result.is_linked)
        formatted_limits = ", ".join(f"{name}={value}" for name, value in result.limits.items())
        limits_line = f"\nLimits: {formatted_limits}" if formatted_limits else ""
        header = f"{formatted_header}{limits_line}\nLimit reached: {'yes' if result.limit_reached else 'no'}"
        if not result.content_lines:
            return f"{header}\nContent: No content found from line {result.first_line_number}"

        last_line_number = result.first_line_number + len(result.content_lines) - 1
        line_number_width = len(str(last_line_number))
        content = "".join(
            f"{line_number:>{line_number_width}}|{line}"
            for line_number, line in enumerate(
                result.content_lines,
                start=result.first_line_number,
            )
        )
        return (
            f"{header}\nLines: {result.first_line_number} - {last_line_number}\nContent:\n{content}"
        )

    @classmethod
    def read_file(
        cls,
        *,
        path: str,
        start_line: int = 1,
        end_line: int | None = None,
        encoding: str = "utf-8",
    ) -> str:
        """
        Read part of a file.
        Args:
            path: Absolute file path in the project, outside excluded directories; a link to a file outside the project is allowed.
            start_line: First line number, starting at 1; defaults to 1.
            end_line: Last line number, inclusive; None reads to the end of the file; defaults to None.
            encoding: File encoding; defaults to utf-8.
        Returns:
            The path, applied limitation, whether end_line omitted later lines, line range, and line-numbered content.
        """

        return cls._format_result(
            cls._read(path=Path(path), start_line=start_line, end_line=end_line, encoding=encoding)
        )
