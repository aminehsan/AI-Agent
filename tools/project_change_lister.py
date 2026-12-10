from pathlib import Path

from .project_snapshot import ProjectSnapshot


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
        changes: dict[str, str] = {}
        remaining = set(initial_entries)
        unreadable = set(self._snapshot.initial_unreadable)
        for path, entry in self._snapshot.iter_current_entries():
            if entry is None:
                unreadable.add(path)
                continue

            key = str(path)
            remaining.discard(key)
            original = initial_entries.get(key)
            if original != entry:
                changes[key] = ProjectSnapshot.describe_entry_change(before=original, after=entry)

        for key in remaining:
            changes[key] = ProjectSnapshot.describe_entry_change(
                before=initial_entries[key], after=None
            )

        lines = [
            f"{status}: {key}"
            for key, status in sorted(changes.items())
            if not any(Path(key).is_relative_to(path) for path in unreadable)
        ]
        if not lines:
            lines.append("No changes found in readable paths." if unreadable else "No changes.")
        if unreadable:
            lines.append("Incomplete comparison. Unreadable paths:")
            lines.extend(sorted(str(path) for path in unreadable))
        return "\n".join(lines)
