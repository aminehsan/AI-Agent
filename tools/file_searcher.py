from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from re import DOTALL, IGNORECASE, MULTILINE, Pattern, compile, escape
from typing import Any

from .utility import format_path, resolve_linked_project_path, should_skip_entry
from .validate import validate_directory_path, validate_max_line_length, validate_search_options


@dataclass(frozen=True, slots=True)
class _FileSearchLine:
    line_number: int
    line: str


@dataclass(frozen=True, slots=True)
class _FileSearchMatch:
    path: Path
    start_line_number: int
    end_line_number: int
    context: tuple[_FileSearchLine, ...]
    lines_truncated: bool


@dataclass(frozen=True, slots=True)
class _FileSearchResult:
    path: Path
    limits: dict[str, Any]
    is_linked: bool
    query: str
    matches: tuple[_FileSearchMatch, ...]
    searched_file_count: int
    matched_file_count: int
    skipped_path_count: int
    limit_reached: bool
    lines_truncated: bool


@dataclass(frozen=True, slots=True)
class _SearchOptions:
    path: Path
    root: Path
    pattern: Pattern[str]
    file_patterns: tuple[str, ...]
    include_hidden: bool
    excluded_names: frozenset[str]
    scan_limit: int | None
    max_line_length: int | None
    encoding: str


@dataclass(slots=True)
class _SearchProgress:
    matches: list[_FileSearchMatch] = field(default_factory=list)
    searched_file_count: int = 0
    skipped_path_count: int = 0


class FileSearcher:
    @staticmethod
    def _matches_file_pattern(path: Path, root: Path, patterns: tuple[str, ...]) -> bool:
        relative_path = path.relative_to(root)
        return not patterns or any(
            relative_path.full_match(pattern) if "/" in pattern else relative_path.match(pattern)
            for pattern in patterns
        )

    @staticmethod
    def _shorten_line(
        line: str, match_start: int, match_end: int, max_line_length: int | None
    ) -> str:
        line = line.rstrip("\r\n")
        match_start = max(0, min(len(line), match_start))
        match_end = max(match_start, min(len(line), match_end))
        if max_line_length is None or len(line) <= max_line_length:
            return line
        match_length = match_end - match_start
        start = max(0, match_start - max(0, max_line_length - match_length) // 2)
        start = min(start, len(line) - max_line_length)
        end = start + max_line_length
        return f"{'…' if start else ''}{line[start:end]}{'…' if end < len(line) else ''}"

    @staticmethod
    def _shorten_context_line(line: str, max_line_length: int | None) -> str:
        line = line.rstrip("\r\n")
        if max_line_length is None or len(line) <= max_line_length:
            return line
        return f"{line[:max_line_length]}…"

    @classmethod
    def _search_file(
        cls, file_path: Path, options: _SearchOptions, remaining: int | None
    ) -> list[_FileSearchMatch] | None:
        found: list[_FileSearchMatch] = []
        display_path = options.path / file_path.relative_to(options.root)
        try:
            with file_path.open(mode="r", encoding=options.encoding, newline="") as file:
                content = file.read()

            lines = content.splitlines(keepends=True)
            line_starts = [0]
            for line in lines[:-1]:
                line_starts.append(line_starts[-1] + len(line))

            for match in options.pattern.finditer(content):
                start_offset, end_offset = match.span()
                if start_offset == len(content) and (
                    not content or content[-1] in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
                ):
                    continue

                start_line_number = bisect_right(line_starts, start_offset)
                end_line_number = bisect_right(line_starts, max(start_offset, end_offset - 1))
                context: list[_FileSearchLine] = []
                lines_truncated = False
                for line_number in range(
                    max(1, start_line_number - 1),
                    min(len(lines), end_line_number + 1) + 1,
                ):
                    line = lines[line_number - 1]
                    if start_line_number <= line_number <= end_line_number:
                        line_offset = line_starts[line_number - 1]
                        displayed_line = cls._shorten_line(
                            line=line,
                            match_start=start_offset - line_offset,
                            match_end=end_offset - line_offset,
                            max_line_length=options.max_line_length,
                        )
                    else:
                        displayed_line = cls._shorten_context_line(
                            line=line, max_line_length=options.max_line_length
                        )
                    if (
                        options.max_line_length is not None
                        and len(line.rstrip("\r\n")) > options.max_line_length
                    ):
                        lines_truncated = True
                    context.append(_FileSearchLine(line_number=line_number, line=displayed_line))

                found.append(
                    _FileSearchMatch(
                        path=display_path,
                        start_line_number=start_line_number,
                        end_line_number=end_line_number,
                        context=tuple(context),
                        lines_truncated=lines_truncated,
                    )
                )
                if remaining is not None and len(found) >= remaining:
                    break

        except OSError, UnicodeError:
            return None

        return found

    @classmethod
    def _visit(cls, directory: Path, options: _SearchOptions, progress: _SearchProgress) -> None:
        try:
            entries = sorted(
                directory.iterdir(), key=lambda entry: (entry.name.casefold(), entry.name)
            )
        except OSError:
            if directory == options.root:
                raise
            progress.skipped_path_count += 1
            return

        for entry in entries:
            if options.scan_limit is not None and len(progress.matches) >= options.scan_limit:
                return
            try:
                if should_skip_entry(
                    entry,
                    excluded_names=options.excluded_names,
                    include_hidden=options.include_hidden,
                ):
                    continue
                if entry.is_symlink() or entry.is_junction():
                    continue
                if entry.is_dir():
                    cls._visit(directory=entry, options=options, progress=progress)
                elif entry.is_file() and cls._matches_file_pattern(
                    path=entry, root=options.root, patterns=options.file_patterns
                ):
                    progress.searched_file_count += 1
                    remaining = (
                        None
                        if options.scan_limit is None
                        else options.scan_limit - len(progress.matches)
                    )
                    found = cls._search_file(file_path=entry, options=options, remaining=remaining)
                    if found is None:
                        progress.skipped_path_count += 1
                    elif found:
                        progress.matches.extend(found)

            except OSError:
                progress.skipped_path_count += 1

    @staticmethod
    def _format_limits(
        file_patterns: list[str] | None,
        include_hidden: bool,
        excluded_names: list[str] | None,
        max_results: int | None,
        max_line_length: int | None,
    ) -> dict[str, Any]:
        return {
            name: value
            for name, value in (
                ("file_patterns", file_patterns or None),
                ("include_hidden", False if not include_hidden else None),
                ("excluded_names", excluded_names or None),
                ("max_results", max_results),
                ("max_line_length", max_line_length),
            )
            if value is not None
        }

    @classmethod
    def _search(
        cls,
        path: Path,
        query: str,
        use_regex: bool,
        case_sensitive: bool,
        file_patterns: list[str] | None,
        include_hidden: bool,
        excluded_names: list[str] | None,
        max_results: int | None,
        max_line_length: int | None,
        encoding: str,
    ) -> _FileSearchResult:
        validate_search_options(query, max_results=max_results)
        validate_max_line_length(max_line_length)

        resolved_path, is_linked = resolve_linked_project_path(path, allow_external_link=True)
        validate_directory_path(resolved_path)

        flags = DOTALL | MULTILINE | (0 if case_sensitive else IGNORECASE)
        options = _SearchOptions(
            path=path,
            root=resolved_path,
            pattern=compile(query if use_regex else escape(query), flags),
            file_patterns=tuple(file_patterns or ()),
            include_hidden=include_hidden,
            excluded_names=frozenset(excluded_names or ()),
            scan_limit=max_results + 1 if max_results is not None else None,
            max_line_length=max_line_length,
            encoding=encoding,
        )
        progress = _SearchProgress()
        cls._visit(directory=resolved_path, options=options, progress=progress)
        shown_matches = tuple(progress.matches[:max_results])
        return _FileSearchResult(
            path=path,
            limits=cls._format_limits(
                file_patterns=file_patterns,
                include_hidden=include_hidden,
                excluded_names=excluded_names,
                max_results=max_results,
                max_line_length=max_line_length,
            ),
            is_linked=is_linked,
            query=query,
            matches=shown_matches,
            searched_file_count=progress.searched_file_count,
            matched_file_count=len({match.path for match in shown_matches}),
            skipped_path_count=progress.skipped_path_count,
            limit_reached=max_results is not None and len(progress.matches) > max_results,
            lines_truncated=any(match.lines_truncated for match in shown_matches),
        )

    @staticmethod
    def _format_match(match: _FileSearchMatch) -> str:
        last_line = match.context[-1].line_number
        line_number_width = len(str(last_line))
        lines = "\n".join(
            f"{'>' if match.start_line_number <= line.line_number <= match.end_line_number else ' '} "
            f"{line.line_number:>{line_number_width}}|{line.line}"
            for line in match.context
        )
        location = str(match.start_line_number)
        if match.end_line_number != match.start_line_number:
            location = f"{location}-{match.end_line_number}"
        return f"{match.path}:{location}\n{lines}"

    @classmethod
    def _format_result(cls, result: _FileSearchResult) -> str:
        formatted_limits = ", ".join(f"{name}={value}" for name, value in result.limits.items())
        limits_line = f"Limits: {formatted_limits}\n" if formatted_limits else ""
        displayed_query = result.query.replace("\r", "\\r").replace("\n", "\\n")
        formatted_header = (
            f"{format_path(result.path, is_linked=result.is_linked)}\n"
            f"{limits_line}"
            f"Query: {displayed_query}\n"
            f"Matches: {len(result.matches)}\n"
            f"Matched files: {result.matched_file_count}\n"
            f"Searched files: {result.searched_file_count}\n"
            f"Skipped paths: {result.skipped_path_count}\n"
            f"Limit reached: {'yes' if result.limit_reached else 'no'}\n"
            f"Lines truncated: {'yes' if result.lines_truncated else 'no'}"
        )
        if not result.matches:
            return f"{formatted_header}\nResults: No matches found"

        content = "\n".join(cls._format_match(match) for match in result.matches)
        return f"{formatted_header}\nResults:\n{content}"

    @classmethod
    def search_files(
        cls,
        *,
        path: str,
        query: str,
        use_regex: bool = False,
        case_sensitive: bool = False,
        file_patterns: list[str] | None = None,
        include_hidden: bool = True,
        excluded_names: list[str] | None = None,
        max_results: int | None = 10,
        max_line_length: int | None = 160,
        encoding: str = "utf-8",
    ) -> str:
        """
        Search file contents recursively; discovered links are not traversed, and excluded project paths are skipped.
        Args:
            path: Absolute directory path in the project, outside excluded project paths; an explicitly supplied link may point outside the project.
            query: Literal text or regular expression to search for; must not be empty.
            use_regex: Whether to interpret query as a regular expression; defaults to False.
            case_sensitive: Whether matching is case-sensitive; defaults to False.
            file_patterns: Glob patterns for relative file paths, such as ["*.py", "src/**/*.ts"]; defaults to None.
            include_hidden: Whether to search hidden files and directories; defaults to True.
            excluded_names: Exact file or directory names to omit at every depth; defaults to None.
            max_results: Maximum number of matches; None means no limit; defaults to 10.
            max_line_length: Maximum original characters per displayed line; None shows the full line; defaults to 160.
            encoding: File encoding; defaults to utf-8.
        Returns:
            Search statistics and matches with absolute paths and context lines. Limit reached means more matches exist; Lines truncated reports shortened displayed lines.
        """

        return cls._format_result(
            cls._search(
                path=Path(path),
                query=query,
                use_regex=use_regex,
                case_sensitive=case_sensitive,
                file_patterns=file_patterns,
                include_hidden=include_hidden,
                excluded_names=excluded_names,
                max_results=max_results,
                max_line_length=max_line_length,
                encoding=encoding,
            )
        )
