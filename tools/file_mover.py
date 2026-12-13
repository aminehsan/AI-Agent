from dataclasses import dataclass
from pathlib import Path

from .utility import format_path, resolve_linked_project_path, resolve_new_project_path
from .validate import (
    validate_file_path,
    validate_non_linked_source_path,
    validate_unused_destination_path,
)


@dataclass(frozen=True, slots=True)
class _FileMoveResult:
    path: Path
    destination_path: Path
    source_is_linked: bool
    destination_is_linked: bool


class FileMover:
    @staticmethod
    def _move(path: Path, destination_path: Path) -> _FileMoveResult:
        resolved_source, source_is_linked = resolve_linked_project_path(path)
        validate_non_linked_source_path(path)
        validate_file_path(resolved_source)

        resolved_destination, destination_is_linked = resolve_new_project_path(destination_path)
        validate_unused_destination_path(resolved_destination)

        resolved_source.rename(resolved_destination)

        return _FileMoveResult(
            path=path,
            destination_path=destination_path,
            source_is_linked=source_is_linked,
            destination_is_linked=destination_is_linked,
        )

    @staticmethod
    def _format_result(result: _FileMoveResult) -> str:
        return (
            f"Source {format_path(result.path, is_linked=result.source_is_linked)}\n"
            f"Destination {format_path(result.destination_path, is_linked=result.destination_is_linked)}\n"
            "Status: moved"
        )

    @classmethod
    def move_file(cls, *, path: str, destination_path: str) -> str:
        """
        Move or rename a file.
        Args:
            path: Absolute file path in the project, outside excluded project paths; the file itself must not be a link.
            destination_path: New absolute path in the project, outside excluded project paths; it must not exist, and its parent must exist.
        Returns:
            The requested paths and move status.
        """

        return cls._format_result(
            cls._move(path=Path(path), destination_path=Path(destination_path))
        )
