from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utility import format_path, resolve_linked_project_path, should_skip_entry
from .validate import validate_directory_path, validate_max_depth


@dataclass(frozen=True, slots=True)
class _FileDirectoryTreeResult:
    path: Path
    limits: dict[str, Any]
    is_linked: bool
    tree_lines: tuple[str, ...]
    link_count: int
    directory_count: int
    file_count: int
    skipped_path_count: int
    limit_reached: bool


class FileDirectoryTree:
    @classmethod
    def _visit(
        cls,
        directory: Path,
        prefix: str,
        depth: int,
        max_depth: int | None,
        include_hidden: bool,
        excluded_names: frozenset[str],
        tree_lines: list[str],
    ) -> tuple[int, int, int, int, bool]:
        link_count = 0
        directory_count = 0
        file_count = 0
        skipped_path_count = 0
        limit_reached = False
        entries = []
        try:
            for entry in directory.iterdir():
                try:
                    if should_skip_entry(
                        entry, excluded_names=excluded_names, include_hidden=include_hidden
                    ):
                        continue
                    is_link = entry.is_symlink() or entry.is_junction()
                    entries.append((entry, is_link, not is_link and entry.is_dir()))
                except OSError:
                    skipped_path_count += 1
        except OSError:
            if depth == 1:
                raise
            tree_lines.append(f"{prefix}└── (unreadable)")
            return 0, 0, 0, skipped_path_count + 1, False
        entries.sort(
            key=lambda item: (
                not item[2],
                item[0].name.casefold(),
                item[0].name,
            )
        )

        for index, (entry, is_link, is_directory) in enumerate(entries):
            is_last = index == len(entries) - 1
            connector = "└── " if is_last else "├── "
            child_prefix = prefix + ("    " if is_last else "│   ")
            if is_link:
                label = f"{entry.name}@"
                link_count += 1
            elif is_directory:
                label = f"{entry.name}/"
                directory_count += 1
                if max_depth is not None and depth >= max_depth:
                    label += " [depth limit]"
                    limit_reached = True
            else:
                label = entry.name
                file_count += 1
            tree_lines.append(f"{prefix}{connector}{label}")
            if is_directory and (max_depth is None or depth < max_depth):
                child_links, child_directories, child_files, child_skipped, child_limited = (
                    cls._visit(
                        directory=entry,
                        prefix=child_prefix,
                        depth=depth + 1,
                        max_depth=max_depth,
                        include_hidden=include_hidden,
                        excluded_names=excluded_names,
                        tree_lines=tree_lines,
                    )
                )
                link_count += child_links
                directory_count += child_directories
                file_count += child_files
                skipped_path_count += child_skipped
                limit_reached = limit_reached or child_limited

        return link_count, directory_count, file_count, skipped_path_count, limit_reached

    @staticmethod
    def _format_limits(
        max_depth: int | None, include_hidden: bool, excluded_names: list[str] | None
    ) -> dict[str, Any]:
        return {
            name: value
            for name, value in (
                ("max_depth", max_depth),
                ("include_hidden", False if not include_hidden else None),
                ("excluded_names", excluded_names or None),
            )
            if value is not None
        }

    @classmethod
    def _build(
        cls,
        path: Path,
        max_depth: int | None,
        include_hidden: bool,
        excluded_names: list[str] | None,
    ) -> _FileDirectoryTreeResult:
        validate_max_depth(max_depth)
        resolved_path, is_linked = resolve_linked_project_path(path)
        validate_directory_path(resolved_path)

        tree_lines = [f"{path.name}/" if path.name else str(path)]
        excluded_name_set = frozenset(excluded_names or ())
        link_count, directory_count, file_count, skipped_path_count, limit_reached = cls._visit(
            directory=resolved_path,
            prefix="",
            depth=1,
            max_depth=max_depth,
            include_hidden=include_hidden,
            excluded_names=excluded_name_set,
            tree_lines=tree_lines,
        )
        if len(tree_lines) == 1:
            tree_lines.append("└── (no visible entries)")

        return _FileDirectoryTreeResult(
            path=path,
            limits=cls._format_limits(
                max_depth=max_depth,
                include_hidden=include_hidden,
                excluded_names=excluded_names,
            ),
            is_linked=is_linked,
            tree_lines=tuple(tree_lines),
            link_count=link_count,
            directory_count=directory_count,
            file_count=file_count,
            skipped_path_count=skipped_path_count,
            limit_reached=limit_reached,
        )

    @staticmethod
    def _format_result(result: _FileDirectoryTreeResult) -> str:
        formatted_limits = ", ".join(f"{name}={value}" for name, value in result.limits.items())
        limits_line = f"Limits: {formatted_limits}\n" if formatted_limits else ""
        formatted_tree = "\n".join(result.tree_lines)
        return (
            f"{format_path(result.path, is_linked=result.is_linked)}\n"
            f"{limits_line}"
            f"Links: {result.link_count}\n"
            f"Directories: {result.directory_count}\n"
            f"Files: {result.file_count}\n"
            f"Skipped paths: {result.skipped_path_count}\n"
            f"Limit reached: {'yes' if result.limit_reached else 'no'}\n"
            f"Tree:\n{formatted_tree}"
        )

    @classmethod
    def list_file_directory(
        cls,
        *,
        path: str,
        max_depth: int | None = None,
        include_hidden: bool = True,
        excluded_names: list[str] | None = None,
    ) -> str:
        """
        Display files and directories as a tree; links are shown but not traversed.
        Args:
            path: Absolute directory path in the project, outside excluded directories; an explicitly supplied link must point inside the project, and excluded paths are not shown.
            max_depth: Maximum depth below the root; None means no limit; defaults to None.
            include_hidden: Whether to show hidden files and directories; defaults to True.
            excluded_names: Exact names to omit at every depth; defaults to None.
        Returns:
            The path, applied limitation, tree, displayed item counts, unreadable-path count, and whether traversal stopped at the depth limit.
        """

        return cls._format_result(
            cls._build(
                path=Path(path),
                max_depth=max_depth,
                include_hidden=include_hidden,
                excluded_names=excluded_names,
            )
        )
