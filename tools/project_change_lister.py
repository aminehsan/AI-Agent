from pathlib import Path

from .project_snapshot import ProjectSnapshot
from .utility import format_path


class ProjectChangeLister:
    def __init__(self, snapshot: ProjectSnapshot) -> None:
        self._snapshot = snapshot

    def list_project_changes(self) -> str:
        """
        List project paths that differ from the start of the current run.
        Returns:
            Absolute paths and their added, modified, or deleted status. Moves appear as a deletion and an addition. Unreadable paths are reported separately.
        """

        initial_entries = self._snapshot.initial_entries
        unreadable = set(self._snapshot.initial_unreadable)
        remaining = set(initial_entries)
        changes: dict[str, str] = {}

        for path, entry in self._snapshot.iter_current_entries():
            key = str(path)
            if entry is None:
                unreadable.add(key)
                continue
            remaining.discard(key)
            original = initial_entries.get(key)
            if original != entry:
                changes[key] = self._snapshot.describe_entry_change(before=original, after=entry)

        for key in remaining:
            changes[key] = self._snapshot.describe_entry_change(
                before=initial_entries[key], after=None
            )

        lines = [
            f"{status}: {key}"
            for key, status in sorted(changes.items())
            if not self._snapshot.is_unreadable(path=Path(key), unreadable=unreadable)
        ]
        if lines:
            lines.insert(0, f"Project changes ({len(lines)}):")
        else:
            lines.append("No changes found in readable paths." if unreadable else "No changes.")
        if unreadable:
            lines.append(f"Incomplete comparison. Unreadable paths ({len(unreadable)}):")
            lines.extend(sorted(unreadable))
        lines.insert(0, format_path(self._snapshot.path))
        return "\n".join(lines)
