from dataclasses import dataclass
from os import fstat
from pathlib import Path
from typing import TextIO

from .utility import format_path, has_file_changed, resolve_linked_project_path
from .validate import (
    validate_edit_text,
    validate_file_path,
    validate_not_hard_linked,
    validate_single_occurrence,
)


@dataclass(frozen=True, slots=True)
class _FileEditResult:
    path: Path
    is_linked: bool


class FileEditor:
    @staticmethod
    def _write_content(file: TextIO, content: str) -> None:
        file.seek(0)
        file.write(content)
        file.flush()
        file.truncate()
        file.flush()

    @classmethod
    def _edit(cls, path: Path, old_text: str, new_text: str, encoding: str) -> _FileEditResult:
        validate_edit_text(old_text=old_text, new_text=new_text)

        resolved_path, is_linked = resolve_linked_project_path(path)

        validate_file_path(resolved_path)

        with resolved_path.open(mode="r+", encoding=encoding, newline="") as file:
            original_stat = fstat(file.fileno())
            validate_not_hard_linked(original_stat.st_nlink)
            content = file.read()
            validate_single_occurrence(content, old_text=old_text)
            updated_content = content.replace(old_text, new_text, count=1)

            if has_file_changed(resolved_path, original_stat=original_stat) or (
                fstat(fd=file.fileno()).st_nlink != 1
            ):
                raise ValueError("The file changed during editing. Read it again before retrying.")

            try:
                cls._write_content(file=file, content=updated_content)
            except Exception:
                try:
                    cls._write_content(file=file, content=content)
                except Exception as error:
                    raise RuntimeError(
                        "File editing failed and restoring the original content also failed."
                    ) from error
                raise

        return _FileEditResult(path=path, is_linked=is_linked)

    @staticmethod
    def _format_result(result: _FileEditResult) -> str:
        return f"{format_path(result.path, is_linked=result.is_linked)}\nStatus: edited"

    @classmethod
    def edit_file(cls, *, path: str, old_text: str, new_text: str, encoding: str = "utf-8") -> str:
        """
        Replace a single exact occurrence of text in an existing file.
        Args:
            path: Absolute path of a text file inside the project and outside excluded directories; linked targets must remain inside the project, and hard-linked files cannot be edited.
            old_text: Non-empty text that must occur at exactly one position, counting overlapping matches; case, whitespace, and line endings must match.
            new_text: Different text to insert exactly as provided; an empty string removes the matched text.
            encoding: Text encoding used to read and write the file; defaults to utf-8.
        Returns:
            The requested path and edit status.
        """

        return cls._format_result(
            cls._edit(path=Path(path), old_text=old_text, new_text=new_text, encoding=encoding)
        )
