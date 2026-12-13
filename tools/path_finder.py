from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utility import format_path, is_windows_os, resolve_linked_project_path, should_skip_entry
from .validate import validate_directory_path, validate_search_options


@dataclass(frozen=True, slots=True)
class _PathMatch:
    relative_path: Path
    kind: str


@dataclass(frozen=True, slots=True)
class _PathFindResult:
    path: Path
    limits: dict[str, Any]
    is_linked: bool
    query: str
    matches: tuple[_PathMatch, ...]
    skipped_path_count: int
    limit_reached: bool


@dataclass(frozen=True, slots=True)
class _PathFindOptions:
    root: Path
    query: str
    use_glob: bool
    match_relative_path: bool
    directories_only: bool
    case_sensitive: bool
    include_hidden: bool
    excluded_names: frozenset[str]
    scan_limit: int | None


class PathFinder:
    @classmethod
    def _visit(cls, directory: Path, options: _PathFindOptions, matches: list[_PathMatch]) -> int:
        try:
            entries = sorted(
                directory.iterdir(), key=lambda entry: (entry.name.casefold(), entry.name)
            )
        except OSError:
            if directory == options.root:
                raise
            return 1

        skipped_path_count = 0

        for entry in entries:
            if options.scan_limit is not None and len(matches) >= options.scan_limit:
                break

            try:
                if should_skip_entry(
                    entry,
                    excluded_names=options.excluded_names,
                    include_hidden=options.include_hidden,
                ):
                    continue

                is_link = entry.is_symlink() or entry.is_junction()
                is_directory = not is_link and entry.is_dir()
                relative_path = entry.relative_to(options.root)

                if options.use_glob:
                    candidate = relative_path if options.match_relative_path else Path(entry.name)
                    is_match = candidate.full_match(
                        options.query, case_sensitive=options.case_sensitive
                    )
                else:
                    name = entry.name if options.case_sensitive else entry.name.casefold()
                    is_match = name == options.query

                if is_match and (not options.directories_only or is_directory):
                    if is_link:
                        kind = "Link"
                    elif is_directory:
                        kind = "Directory"
                    elif entry.is_file():
                        kind = "File"
                    else:
                        continue

                    matches.append(_PathMatch(relative_path=relative_path, kind=kind))
                    if options.scan_limit is not None and len(matches) >= options.scan_limit:
                        break

                if is_directory:
                    skipped_path_count += cls._visit(
                        directory=entry, options=options, matches=matches
                    )

            except OSError:
                skipped_path_count += 1

        return skipped_path_count

    @staticmethod
    def _format_limits(
        max_results: int | None, include_hidden: bool, excluded_names: list[str] | None
    ) -> dict[str, Any]:
        return {
            name: value
            for name, value in (
                ("max_results", max_results),
                ("include_hidden", False if not include_hidden else None),
                ("excluded_names", excluded_names or None),
            )
            if value is not None
        }

    @classmethod
    def _find(
        cls,
        path: Path,
        query: str,
        use_glob: bool,
        case_sensitive: bool,
        include_hidden: bool,
        excluded_names: list[str] | None,
        max_results: int | None,
    ) -> _PathFindResult:
        validate_search_options(query, max_results=max_results)

        resolved_path, is_linked = resolve_linked_project_path(path)
        validate_directory_path(resolved_path)

        separators = ("/", "\\") if is_windows_os() else ("/",)
        options = _PathFindOptions(
            root=resolved_path,
            query=query if use_glob or case_sensitive else query.casefold(),
            use_glob=use_glob,
            match_relative_path=any(separator in query for separator in separators),
            directories_only=use_glob and query.endswith(separators),
            case_sensitive=case_sensitive,
            include_hidden=include_hidden,
            excluded_names=frozenset(excluded_names or ()),
            scan_limit=max_results + 1 if max_results is not None else None,
        )

        matches: list[_PathMatch] = []
        skipped_path_count = cls._visit(directory=resolved_path, options=options, matches=matches)

        return _PathFindResult(
            path=path,
            limits=cls._format_limits(
                max_results=max_results,
                include_hidden=include_hidden,
                excluded_names=excluded_names,
            ),
            is_linked=is_linked,
            query=query,
            matches=tuple(matches[:max_results]),
            skipped_path_count=skipped_path_count,
            limit_reached=max_results is not None and len(matches) > max_results,
        )

    @staticmethod
    def _format_result(result: _PathFindResult) -> str:
        formatted_limits = ", ".join(f"{name}={value}" for name, value in result.limits.items())
        limits_line = f"Limits: {formatted_limits}\n" if formatted_limits else ""
        displayed_query = result.query.replace("\r", "\\r").replace("\n", "\\n")
        header = (
            f"{format_path(result.path, is_linked=result.is_linked)}\n"
            f"{limits_line}"
            f"Query: {displayed_query}\n"
            f"Matches: {len(result.matches)}\n"
            f"Skipped paths: {result.skipped_path_count}\n"
            f"Limit reached: {'yes' if result.limit_reached else 'no'}"
        )
        if not result.matches:
            return f"{header}\nResults: No matches found"

        content = "\n".join(
            f"{match.kind}: {result.path / match.relative_path}" for match in result.matches
        )
        return f"{header}\nResults:\n{content}"

    @classmethod
    def find_paths(
        cls,
        *,
        path: str,
        query: str,
        use_glob: bool = False,
        case_sensitive: bool = False,
        include_hidden: bool = True,
        excluded_names: list[str] | None = None,
        max_results: int | None = 30,
    ) -> str:
        """
        Find files and directories recursively by name or glob pattern.
        Discovered links are not traversed, and excluded project paths are skipped; matching links are reported.
        Args:
            path: Absolute directory path in the project, outside excluded project paths; an explicitly supplied link must point inside the project.
            query: Exact name or glob pattern; must not be empty. A pattern without separators matches at any depth, while one with separators matches relative to path; a trailing separator matches directories only.
            use_glob: Whether to interpret query as a glob pattern; defaults to False.
            case_sensitive: Whether matching is case-sensitive; defaults to False.
            include_hidden: Whether to include hidden files and directories; defaults to True.
            excluded_names: Exact names to omit at every depth; defaults to None.
            max_results: Maximum number of matches; None means no limit; defaults to 30.
        Returns:
            Absolute paths with each item type, applied limitation, match and skipped-path counts. Limit reached means more matches exist.
        """

        return cls._format_result(
            cls._find(
                path=Path(path),
                query=query,
                use_glob=use_glob,
                case_sensitive=case_sensitive,
                include_hidden=include_hidden,
                excluded_names=excluded_names,
                max_results=max_results,
            )
        )
