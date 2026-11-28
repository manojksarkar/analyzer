"""
Source extraction and libclang TranslationUnit management.

- SourceExtractor: reads and caches source files, extracts line ranges and
  cursor extents as raw text.
- TranslationUnitParser: creates and caches libclang TUs with the correct
  std and include args.
"""

import ctypes
import logging
import os
from collections import OrderedDict
from pathlib import Path
from typing import Dict, List, Optional, Set

import clang.cindex as ci

# engine/core, on the path in this process: flowchart_engine.py puts engine/ there before it
# imports this package. The same constant Phase 1 parses with, so the CFGs and the model's
# call edges come from the same AST.
from core.clang_options import PARSE_KEEP_GOING
from cpp_tokens import strip_comments

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Source extraction
# ---------------------------------------------------------------------------

class SourceLines(list):
    """A file's lines as text -- UTF-8, a byte that is not replaced, each ending in `\\n` --
    with each line's bytes in `raw`. libclang's columns count BYTES: a Korean character is
    one character but 3 bytes in UTF-8 (2 in CP949), so a cut by characters after one lands
    on the wrong text (2026-11-28)."""

    def __init__(self, data: bytes) -> None:
        self.raw: List[bytes] = data.splitlines(keepends=True)
        super().__init__(_text_line(r) for r in self.raw)


class _SourceRangeList(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint), ("ranges", ctypes.POINTER(ci.SourceRange))]


def skipped_lines(tu: ci.TranslationUnit, file_name: str) -> Set[int]:
    """The lines of `file_name` the preprocessor skipped in `tu` -- an `#if` branch the build
    leaves out, its bounding `#if` / `#else` / `#endif` lines too (`clang_getAllSkippedRanges`;
    the TU is parsed with PARSE_DETAILED_PROCESSING_RECORD). Empty when libclang cannot say."""
    try:
        lib = ci.conf.lib
        get_all, dispose = lib.clang_getAllSkippedRanges, lib.clang_disposeSourceRangeList
        get_all.argtypes, get_all.restype = [ci.TranslationUnit], ctypes.POINTER(_SourceRangeList)
        dispose.argtypes, dispose.restype = [ctypes.POINTER(_SourceRangeList)], None
        found = get_all(tu)
    except (AttributeError, ctypes.ArgumentError, TypeError):
        return set()
    if not found:
        return set()
    want = os.path.normcase(os.path.abspath(file_name))
    lines: Set[int] = set()
    try:
        for i in range(found.contents.count):
            span = found.contents.ranges[i]
            if span.start.file and os.path.normcase(os.path.abspath(span.start.file.name)) == want:
                lines.update(range(span.start.line, span.end.line + 1))
    finally:
        dispose(found)
    return lines


def _text_line(raw: bytes) -> str:
    """One line as `open(..., errors="replace").readlines()` reads it: `\\r\\n` and `\\r` as `\\n`."""
    text = raw.decode("utf-8", errors="replace")
    if text.endswith("\r\n"):
        return text[:-2] + "\n"
    return text[:-1] + "\n" if text.endswith("\r") else text


class SourceExtractor:
    """Reads source files and provides text extraction helpers."""

    def __init__(self, base_path: str) -> None:
        self._base_path = Path(base_path)
        self._cache: Dict[str, List[str]] = {}

    def get_lines(self, relative_file: str) -> List[str]:
        """Return all lines for a source file (cached): a `SourceLines`."""
        if relative_file not in self._cache:
            abs_path = self._base_path / relative_file
            if not abs_path.exists():
                raise FileNotFoundError(f"Source file not found: {abs_path}")
            self._cache[relative_file] = SourceLines(abs_path.read_bytes())
        return self._cache[relative_file]

    def extract_by_lines(self, relative_file: str,
                         start_line: int, end_line: int) -> str:
        """Extract function source strictly by 1-indexed line range."""
        lines = self.get_lines(relative_file)
        return "".join(lines[start_line - 1: end_line])

    @staticmethod
    def get_extent_text(lines: List[str],
                        start_line: int, end_line: int,
                        start_col: int, end_col: int,
                        skipped: Optional[Set[int]] = None) -> str:
        """
        Extract text for a cursor extent, without its comments (`strip_comments`) and
        without preprocessor lines: a directive (`#if FEATURE == ON`), and the `skipped`
        lines of a branch the build leaves out (`skipped_lines`) -- not code that runs.
        All line/column values are 1-indexed (as returned by libclang); a column counts
        bytes, so a line is cut in its bytes -- `lines.raw` of a `SourceLines`, else the
        line's UTF-8.
        """
        if not lines:
            return ""

        # Clamp to valid range
        start_line = max(1, min(start_line, len(lines)))
        end_line = max(start_line, min(end_line, len(lines)))
        raw = getattr(lines, "raw", None)

        def cut(i: int, start: int, end: Optional[int] = None) -> str:
            data = raw[i] if raw is not None else lines[i].encode("utf-8")
            return data[start:end].decode("utf-8", errors="replace")

        if start_line == end_line:
            return strip_comments(cut(start_line - 1, start_col - 1, end_col - 1)).strip()

        result: List[str] = []
        result.append(cut(start_line - 1, start_col - 1).rstrip())
        directive = False                           # inside a directive continued with `\`
        for i in range(start_line, end_line - 1):
            text = lines[i].rstrip()
            if directive or text.lstrip().startswith("#"):
                directive = text.endswith("\\")
            elif not (skipped and i + 1 in skipped):
                result.append(text)
        result.append(cut(end_line - 1, 0, end_col - 1).rstrip())
        return strip_comments("\n".join(result))

    def abs_path(self, relative_file: str) -> str:
        return str(self._base_path / relative_file)


# ---------------------------------------------------------------------------
# Translation Unit management
# ---------------------------------------------------------------------------

class TranslationUnitParser:
    """Creates and caches libclang TranslationUnits."""

    _PARSE_OPTIONS = (
        ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD
        | ci.TranslationUnit.PARSE_INCOMPLETE
        | ci.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES
        | PARSE_KEEP_GOING
    )

    # How many parsed TUs to keep. Small on purpose: functions are processed grouped by
    # source file, so 1 would already hit most of the time; the margin covers the
    # header-resolution retry, which opens an *including* TU while the current one is live.
    # Each retained full-body TU can be tens to hundreds of MB on firmware-scale sources,
    # so this bound is what keeps peak memory flat instead of growing with file count.
    DEFAULT_TU_CACHE_SIZE = 4

    def __init__(self, std: str, extra_clang_args: List[str],
                 tu_cache_size: int = DEFAULT_TU_CACHE_SIZE) -> None:
        self._std = std
        self._extra_args = extra_clang_args
        self._index = ci.Index.create()
        self._tu_cache: "OrderedDict[str, ci.TranslationUnit]" = OrderedDict()
        self._tu_cache_size = max(1, int(tu_cache_size))

    def _build_args(self) -> List[str]:
        # Pull the shared default macro defines from core.config so this
        # re-parser inherits the same `-DPUBLIC=`, `-DPROTECTED=`, etc. that
        # Phase 1's parser uses. Without these, libclang reports
        # "unknown type name 'PUBLIC'" warnings on every project that hides
        # visibility behind macros, and the resulting AST is incomplete.
        try:
            from core.config import default_clang_macro_defs
            macro_defs = default_clang_macro_defs()
        except Exception:
            macro_defs = []
        args = [f"-std={self._std}", "-x", "c++"] + macro_defs
        for extra in self._extra_args:
            if extra not in args:
                args.append(extra)
        return args

    def _cached(self, key: str, build) -> ci.TranslationUnit:
        """LRU-bounded TU cache (doc 09, M1).

        The cache was unbounded and never cleared, so a run held one syntax tree per source
        file it touched for the whole phase — and `get_tu_full` deliberately parses WITH
        function bodies, which is the expensive kind. Peak memory therefore grew with FILE
        COUNT, not with change size: even a one-line incremental on a large codebase paid
        for every file it visited. Per job, so it multiplies by concurrency, and it is the
        first thing that exhausts a container on a big repo.

        A small bound is enough because the engine processes functions grouped by source
        file (`by_file` in flowchart_engine), so access has strong locality; the margin above
        1 is for the header-resolution retry, which reaches into an *including* TU while the
        current one is still in use.

        Evicting is safe. libclang's Python `Cursor` holds a `_tu` reference, so a TU stays
        alive as long as any cursor taken from it is still reachable — dropping our entry
        frees only the ones nobody is using. (That is the same mechanism `engine/parser.py`
        relies on when it assigns `oc._tu = c._tu` to keep a borrowed cursor valid.)
        """
        tu = self._tu_cache.get(key)
        if tu is not None:
            self._tu_cache.move_to_end(key)          # mark most-recently-used
            return tu
        tu = build()
        self._tu_cache[key] = tu
        while len(self._tu_cache) > self._tu_cache_size:
            evicted, _ = self._tu_cache.popitem(last=False)
            logger.debug("Evicted cached TU (cap %d): %s", self._tu_cache_size, evicted)
        return tu

    def get_tu(self, abs_path: str) -> ci.TranslationUnit:
        """Return (cached) TranslationUnit for a source file."""
        def _build():
            args = self._build_args()
            logger.debug("Parsing TU: %s", abs_path)
            tu = self._index.parse(abs_path, args=args,
                                   options=self._PARSE_OPTIONS)
            if tu is None:
                raise RuntimeError(f"libclang failed to parse: {abs_path}")
            self._log_diagnostics(tu, abs_path)
            return tu

        return self._cached(abs_path, _build)

    def get_tu_full(self, abs_path: str) -> ci.TranslationUnit:
        """
        Return a TranslationUnit parsed WITHOUT skipping function bodies.
        Used when we need to traverse the actual function body for CFG building.
        """
        def _build():
            args = self._build_args()
            logger.debug("Parsing full TU (with bodies): %s", abs_path)
            options = (
                ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD
                | ci.TranslationUnit.PARSE_INCOMPLETE
                | PARSE_KEEP_GOING
            )
            tu = self._index.parse(abs_path, args=args, options=options)
            if tu is None:
                raise RuntimeError(f"libclang failed to parse: {abs_path}")
            self._log_diagnostics(tu, abs_path)
            return tu

        return self._cached(abs_path + "__full", _build)

    @staticmethod
    def _log_diagnostics(tu: ci.TranslationUnit, path: str) -> None:
        errors = [d for d in tu.diagnostics
                  if d.severity >= ci.Diagnostic.Error]
        if errors:
            logger.warning("%d error(s) in %s (AST may be incomplete)",
                           len(errors), path)
            # Log the first few errors at WARNING so the user can see which
            # headers are missing and add the appropriate --clang-arg=-I flags.
            for d in errors[:5]:
                logger.warning("  clang: %s", d.spelling)
            if len(errors) > 5:
                logger.warning("  ... and %d more (use --verbose for all)",
                               len(errors) - 5)
            if any("file not found" in (d.spelling or "").lower() for d in errors):
                logger.warning(
                    "  Hint: add missing include paths via "
                    "--clang-arg=-I/path/to/headers"
                )
