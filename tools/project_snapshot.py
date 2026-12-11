from collections.abc import Iterator
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from os import readlink, stat_result
from pathlib import Path
from stat import S_ISDIR, S_ISREG
from types import MappingProxyType
from typing import Literal

from settings import settings

from .utility import has_file_changed, is_path_link, is_windows_os
from .validate import validate_logical_project_path, validate_non_project_root_path


@dataclass(frozen=True, slots=True)
class _ProjectEntry:
    kind: Literal["file", "directory", "link", "other"]
    content: bytes | str | None = None


class ProjectSnapshot:
    def __init__(self) -> None:
        self._path = settings.project_root
        initial_entries: dict[str, _ProjectEntry] = {}
        initial_unreadable: set[str] = set()

        for path, entry in self.iter_current_entries():
            if entry is None:
                initial_unreadable.add(str(path))
            else:
                initial_entries[str(path)] = entry
        self.initial_entries = MappingProxyType(initial_entries)
        self.initial_unreadable = frozenset(initial_unreadable)

    @staticmethod
    def describe_entry_change(before: _ProjectEntry | None, after: _ProjectEntry | None) -> str:
        if before is None:
            return f"Added ({after.kind})" if after is not None else "Modified"
        if after is None:
            return f"Deleted ({before.kind})"
        if before.kind != after.kind:
            return f"Modified ({before.kind} to {after.kind})"
        return f"Modified ({after.kind})"

    @staticmethod
    def _read_entry(path: Path, original_stat: stat_result) -> _ProjectEntry:
        if is_path_link(path, lstat_result=original_stat):
            return _ProjectEntry(kind="link", content=readlink(path))

        mode = original_stat.st_mode
        if S_ISDIR(mode):
            return _ProjectEntry(kind="directory")
        if S_ISREG(mode):
            content = path.read_bytes()
            if has_file_changed(path, original_stat=original_stat):
                raise OSError(f"File changed while being read: {path}")
            return _ProjectEntry(kind="file", content=content)

        return _ProjectEntry(kind="other")

    def iter_current_entries(self) -> Iterator[tuple[Path, _ProjectEntry | None]]:
        excluded_paths = settings.excluded_project_directories
        if any(self._path.is_relative_to(path) for path in excluded_paths):
            return

        directories = [self._path]
        while directories:
            directory = directories.pop()
            try:
                if is_path_link(directory):
                    yield directory, None
                    continue
                entries = list(directory.iterdir())
            except OSError:
                yield directory, None
                continue

            for path in entries:
                if path in excluded_paths:
                    continue
                try:
                    entry: _ProjectEntry | None = self._read_entry(
                        path=path,
                        original_stat=path.lstat(),
                    )
                except OSError:
                    entry = None
                if entry is not None and entry.kind == "directory":
                    directories.append(path)
                yield path, entry

    def _read_current_path(self, path: Path) -> _ProjectEntry | None:
        current = self._path
        current_stat = current.lstat()
        if not S_ISDIR(current_stat.st_mode) or current.is_junction():
            raise OSError(f"Path is no longer a regular directory: {current}")

        try:
            for part in path.relative_to(self._path).parts:
                if not S_ISDIR(current_stat.st_mode) or current.is_junction():
                    return None
                if is_windows_os() and part not in (entry.name for entry in current.iterdir()):
                    return None
                current /= part
                current_stat = current.lstat()
        except FileNotFoundError, NotADirectoryError:
            return None

        return self._read_entry(path=current, original_stat=current_stat)

    @staticmethod
    def is_unreadable(path: Path, unreadable: AbstractSet[str]) -> bool:
        if not unreadable:
            return False
        return str(path) in unreadable or any(str(parent) in unreadable for parent in path.parents)

    def read_versions(self, path: Path) -> tuple[Path, _ProjectEntry | None, _ProjectEntry | None]:
        validate_logical_project_path(path)
        validate_non_project_root_path(path)

        path = self._path / path.relative_to(self._path)
        if self.is_unreadable(path=path, unreadable=self.initial_unreadable):
            raise OSError(f"Initial version could not be read: {path}")
        return path, self.initial_entries.get(str(path)), self._read_current_path(path)


project_snapshot = ProjectSnapshot()
