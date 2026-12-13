from dataclasses import dataclass
from pathlib import Path

from .utility import format_path, resolve_linked_project_path, resolve_project_path
from .validate import (
    validate_directory_path,
    validate_logical_project_path,
    validate_non_project_root_path,
)


@dataclass(frozen=True, slots=True)
class _DirectoryDeletionResult:
    path: Path
    is_link: bool
    is_linked: bool


class DirectoryDeleter:
    @staticmethod
    def _delete(path: Path) -> _DirectoryDeletionResult:
        validate_logical_project_path(path)
        validate_non_project_root_path(path)

        _, is_linked = resolve_linked_project_path(path.parent)

        if path.is_junction():
            path.rmdir()
            return _DirectoryDeletionResult(path=path, is_link=True, is_linked=True)

        if path.is_symlink() and path.is_dir():
            path.unlink()
            return _DirectoryDeletionResult(path=path, is_link=True, is_linked=True)

        resolved_path = resolve_project_path(path)
        validate_non_project_root_path(resolved_path)
        validate_directory_path(resolved_path)
        resolved_path.rmdir()
        return _DirectoryDeletionResult(path=path, is_link=False, is_linked=is_linked)

    @staticmethod
    def _format_result(result: _DirectoryDeletionResult) -> str:
        status = "link deleted" if result.is_link else "deleted"
        return f"{format_path(result.path, is_linked=result.is_linked)}\nStatus: {status}"

    @classmethod
    def delete_directory(cls, *, path: str) -> str:
        """
        Permanently delete an empty directory or a directory link; deleting a link does not affect its target.
        Args:
            path: Absolute directory path in the project, outside excluded project paths; the project root is not allowed.
        Returns:
            The requested path and deletion status.
        """

        return cls._format_result(cls._delete(Path(path)))
