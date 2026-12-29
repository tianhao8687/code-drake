from __future__ import annotations

import ast
import fnmatch
import io
import os
import stat
import time
import tokenize
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .constants import (
    EXCLUDED_DIRECTORIES_CASEFOLD,
    LANGUAGES,
    MAX_SCAN_ERRORS,
    MAX_SOURCE_FILE_BYTES,
    SKIPPED_FILENAMES_CASEFOLD,
    LanguageSpec,
)


StopCallback = Callable[[], bool]


@dataclass(frozen=True)
class ScanResult:
    project_path: str
    effective_loc: int
    source_files: int
    language_loc: dict[str, int] = field(default_factory=dict)
    skipped_files: int = 0
    skipped_directories: int = 0
    skipped_links: int = 0
    errors: tuple[str, ...] = ()
    duration_ms: int = 0


def is_link_or_reparse(path: Path) -> bool:
    """Reject symlinks and Windows junction/reparse points without following them."""
    try:
        if path.is_symlink():
            return True
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        return bool(attrs & reparse_flag)
    except FileNotFoundError:
        return False
    except OSError:
        # Treat unreadable metadata as unsafe rather than traversing it.
        return True


def checked_project_root(project_path: str | Path) -> Path:
    # Resolving first would hide links both in the selection and in its parents.
    root = Path(project_path).expanduser().absolute()
    for component in (*reversed(root.parents), root):
        if is_link_or_reparse(component):
            raise ValueError(f"项目路径不能包含链接或 Windows junction：{component}")
    if not root.is_dir():
        raise ValueError(f"项目目录不存在：{root}")
    return root


def _is_generated_or_minified(path: Path) -> bool:
    lower = path.name.casefold()
    if lower in SKIPPED_FILENAMES_CASEFOLD:
        return True
    markers = (
        ".min.js", ".min.css", ".bundle.js", ".bundle.css",
        ".generated.", ".g.cs", ".designer.cs", ".pb.go",
        ".gen.go", ".freezed.dart", ".g.dart", ".generated.ts",
    )
    return any(marker in lower for marker in markers) or lower.endswith((".map", ".d.ts"))


def _docstring_lines(source: str) -> set[int]:
    ignored: set[int] = set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return ignored

    nodes = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    for node in ast.walk(tree):
        if not isinstance(node, nodes) or not getattr(node, "body", None):
            continue
        first = node.body[0]
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            start = getattr(first, "lineno", 0)
            end = getattr(first, "end_lineno", start)
            ignored.update(range(start, end + 1))
    return ignored


def _count_python_lines(path: Path) -> int:
    source = path.read_text(encoding="utf-8", errors="ignore")
    ignored_docstrings = _docstring_lines(source)
    meaningful_types = {
        tokenize.NAME,
        tokenize.NUMBER,
        tokenize.STRING,
        tokenize.OP,
        tokenize.ERRORTOKEN,
    }
    lines: set[int] = set()
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type not in meaningful_types:
                continue
            if not token.string.strip():
                continue
            for line_number in range(token.start[0], token.end[0] + 1):
                if line_number not in ignored_docstrings:
                    lines.add(line_number)
    except (tokenize.TokenError, IndentationError):
        # Incomplete files are common during development. Fall back to the generic parser.
        return _count_generic_lines(source, LANGUAGES[path.suffix.casefold()])
    return len(lines)


def _starts_with_any(text: str, index: int, values: tuple[str, ...]) -> str | None:
    for value in values:
        if text.startswith(value, index):
            return value
    return None


def _count_generic_lines(source: str, spec: LanguageSpec) -> int:
    """Lightweight lexer that ignores comments while preserving comment markers in strings."""
    count = 0
    active_block_end: str | None = None
    active_quote: str | None = None
    escaped = False

    for raw_line in source.splitlines():
        index = 0
        output: list[str] = []
        while index < len(raw_line):
            if active_block_end is not None:
                end_at = raw_line.find(active_block_end, index)
                if end_at < 0:
                    index = len(raw_line)
                    break
                index = end_at + len(active_block_end)
                active_block_end = None
                continue

            char = raw_line[index]
            if active_quote is not None:
                output.append(char)
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == active_quote:
                    active_quote = None
                index += 1
                continue

            line_marker = _starts_with_any(raw_line, index, spec.line_comments)
            if line_marker is not None:
                break

            block_started = False
            for start, end in spec.block_comments:
                if raw_line.startswith(start, index):
                    active_block_end = end
                    index += len(start)
                    block_started = True
                    break
            if block_started:
                continue

            if char in spec.quotes:
                active_quote = char
                output.append(char)
                index += 1
                continue

            output.append(char)
            index += 1

        # Ordinary quoted strings do not continue across physical lines. Backticks can.
        if active_quote not in {"`"}:
            active_quote = None
            escaped = False
        if "".join(output).strip():
            count += 1
    return count


def _count_effective_lines(path: Path, spec: LanguageSpec) -> int:
    if spec.parser == "python":
        return _count_python_lines(path)
    source = path.read_text(encoding="utf-8", errors="ignore")
    return _count_generic_lines(source, spec)


class IgnoreRules:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.patterns: tuple[str, ...] = self._load(root / ".codehatchignore")

    @staticmethod
    def _load(path: Path) -> tuple[str, ...]:
        if is_link_or_reparse(path) or not path.is_file():
            return ()
        try:
            values = []
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                value = line.strip().replace("\\", "/")
                if value and not value.startswith("#"):
                    values.append(value.lstrip("/"))
            return tuple(values)
        except OSError:
            return ()

    def matches(self, path: Path, *, directory: bool = False) -> bool:
        if not self.patterns:
            return False
        try:
            relative = path.relative_to(self.root).as_posix()
        except ValueError:
            return True
        candidates = (relative, f"{relative}/" if directory else relative, path.name)
        return any(fnmatch.fnmatch(candidate, pattern) for pattern in self.patterns for candidate in candidates)


def scan_project(project_path: str | Path, should_stop: StopCallback | None = None) -> ScanResult:
    started = time.perf_counter()
    root = checked_project_root(project_path)

    total = 0
    source_files = 0
    skipped_files = 0
    skipped_directories = 0
    skipped_links = 0
    language_loc: dict[str, int] = {}
    errors: list[str] = []
    ignore = IgnoreRules(root)

    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        if should_stop is not None and should_stop():
            raise InterruptedError("scan cancelled")
        current_path = Path(current)
        safe_dirs: list[str] = []
        for name in dirs:
            child = current_path / name
            if name.casefold() in EXCLUDED_DIRECTORIES_CASEFOLD or ignore.matches(child, directory=True):
                skipped_directories += 1
                continue
            if is_link_or_reparse(child):
                skipped_links += 1
                continue
            safe_dirs.append(name)
        dirs[:] = safe_dirs

        for filename in files:
            if should_stop is not None and should_stop():
                raise InterruptedError("scan cancelled")
            path = current_path / filename
            try:
                if ignore.matches(path):
                    skipped_files += 1
                    continue
                if is_link_or_reparse(path):
                    skipped_files += 1
                    skipped_links += 1
                    continue
                if _is_generated_or_minified(path):
                    skipped_files += 1
                    continue
                spec = LANGUAGES.get(path.suffix.casefold())
                if spec is None:
                    continue
                if path.stat().st_size > MAX_SOURCE_FILE_BYTES:
                    skipped_files += 1
                    continue
                loc = _count_effective_lines(path, spec)
                total += loc
                source_files += 1
                language_loc[spec.name] = language_loc.get(spec.name, 0) + loc
            except (OSError, UnicodeError) as exc:
                skipped_files += 1
                if len(errors) < MAX_SCAN_ERRORS:
                    errors.append(f"{path}: {type(exc).__name__}: {exc}")

    duration_ms = int((time.perf_counter() - started) * 1000)
    language_loc = dict(sorted(language_loc.items(), key=lambda item: item[1], reverse=True))
    return ScanResult(
        project_path=str(root),
        effective_loc=total,
        source_files=source_files,
        language_loc=language_loc,
        skipped_files=skipped_files,
        skipped_directories=skipped_directories,
        skipped_links=skipped_links,
        errors=tuple(errors),
        duration_ms=duration_ms,
    )
