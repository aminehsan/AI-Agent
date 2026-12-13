from dataclasses import dataclass
from pathlib import Path

from .utility import format_path, resolve_new_project_path


@dataclass(frozen=True, slots=True)
class _FileCreationResult:
    path: Path
    character_count: int
    is_linked: bool


class FileCreator:
    @staticmethod
    def _create(path: Path, content: str, encoding: str) -> _FileCreationResult:
        resolved_path, is_linked = resolve_new_project_path(path)

        file_created = False
        try:
            with resolved_path.open(mode="x", encoding=encoding, newline="") as file:
                file_created = True
                character_count = file.write(content)
        except Exception:
            if file_created:
                resolved_path.unlink(missing_ok=True)
            raise

        return _FileCreationResult(path=path, character_count=character_count, is_linked=is_linked)

    @staticmethod
    def _format_result(result: _FileCreationResult) -> str:
        return (
            f"{format_path(result.path, is_linked=result.is_linked)}\n"
            f"Status: created\nCharacters: {result.character_count}"
        )

    @classmethod
    def create_file(cls, *, path: str, content: str, encoding: str = "utf-8") -> str:
        """
        Create a new file.
        Args:
            path: Absolute file path in the project, outside excluded project paths; its parent must exist, and the path must not already exist.
            content: Content to write to the file.
            encoding: File encoding; defaults to utf-8.
        Returns:
            The requested path, creation status, and number of characters written.
        """

        return cls._format_result(cls._create(path=Path(path), content=content, encoding=encoding))
