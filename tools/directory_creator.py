from dataclasses import dataclass
from pathlib import Path

from .utility import format_path, resolve_new_project_path


@dataclass(frozen=True, slots=True)
class _DirectoryCreationResult:
    path: Path
    is_linked: bool


class DirectoryCreator:
    @staticmethod
    def _create(path: Path) -> _DirectoryCreationResult:
        resolved_path, is_linked = resolve_new_project_path(path)
        resolved_path.mkdir()
        return _DirectoryCreationResult(path=path, is_linked=is_linked)

    @staticmethod
    def _format_result(result: _DirectoryCreationResult) -> str:
        return f"{format_path(result.path, is_linked=result.is_linked)}\nStatus: created"

    @classmethod
    def create_directory(cls, *, path: str) -> str:
        """
        Create a new directory.
        Args:
            path: Absolute directory path in the project, outside excluded project paths; its parent must exist, and the path must not already exist.
        Returns:
            The requested path and creation status.
        """

        return cls._format_result(cls._create(Path(path)))
