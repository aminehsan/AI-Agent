from difflib import unified_diff
from io import StringIO
from pathlib import Path

from .project_snapshot import ProjectSnapshot
from .utility import format_path


class FileDiffer:
    def __init__(self, snapshot: ProjectSnapshot) -> None:
        self._snapshot = snapshot

    def show_file_diff(self, *, path: str, encoding: str = "utf-8") -> str:
        """
        Show the unified content diff for one file from the start of the current run to now.
        Args:
            path: Absolute file path within the project, deleted files are supported, link targets and excluded paths are outside the comparison.
            encoding: File encoding for both versions; defaults to utf-8.
        Returns:
            The absolute path and the diff, or the status of an unchanged, empty, or binary file.
        """

        file_path, before, after = self._snapshot.read_versions(Path(path))
        if before is None and after is None:
            raise FileNotFoundError(f"No file at the start of this run or now: {file_path}")

        old_content = before.content if before is not None else None
        new_content = after.content if after is not None else None
        if not isinstance(old_content, bytes) and not isinstance(new_content, bytes):
            raise TypeError(f"A regular file must exist in at least one version: {file_path}")

        header = format_path(file_path)
        if before == after:
            return f"{header}\nStatus: Unchanged"

        status = self._snapshot.describe_entry_change(before=before, after=after)
        header = f"{header}\nStatus: {status}"

        try:
            old_text = old_content.decode(encoding) if isinstance(old_content, bytes) else ""
            new_text = new_content.decode(encoding) if isinstance(new_content, bytes) else ""
        except UnicodeDecodeError:
            return f"{header}\nText diff unavailable: file is binary or cannot be decoded as {encoding}."

        if "\0" in old_text or "\0" in new_text:
            return f"{header}\nText diff unavailable: binary content."

        diff = unified_diff(
            StringIO(old_text, newline="\n").readlines(),
            StringIO(new_text, newline="\n").readlines(),
            fromfile="run start" if isinstance(old_content, bytes) else "/dev/null",
            tofile="current" if isinstance(new_content, bytes) else "/dev/null",
        )
        lines = [
            line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n"
            for line in diff
        ]
        return f"{header}\n{''.join(lines)}" if lines else f"{header}\nNo text differences."
