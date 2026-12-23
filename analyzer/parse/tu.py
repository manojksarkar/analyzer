"""libclang: load the library once per process, parse one file into a translation unit."""

from collections.abc import Sequence
from pathlib import Path

from clang import cindex

from analyzer.config.models import Toolchain

# CXTranslationUnit_KeepGoing: an error such as a missing header does not stop the parse, so the rest of
# the file is still read. The Python bindings do not name this flag.
KEEP_GOING = 0x200
PARSE_OPTIONS = KEEP_GOING | cindex.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD

_loaded: dict[str, str | None] = {}


class ParseError(Exception):
    """libclang could not load a file at all."""


def use_toolchain(toolchain: Toolchain) -> None:
    """Point the bindings at the configured libclang, once per process; later calls must agree."""
    wanted = str(toolchain.libclang_path) if toolchain.libclang_path else None
    if "lib" in _loaded:
        if _loaded["lib"] != wanted:
            raise ParseError(f"libclang is already loaded from {_loaded['lib'] or 'the Python package'}")
        return
    if wanted is not None:
        cindex.Config.set_library_file(wanted)
    _loaded["lib"] = wanted


def base_args(
    std: str, extra: Sequence[str], include_dirs: Sequence[Path], clang_include: Path | None
) -> list[str]:
    """`-x c++ -std=...`, the project's own arguments, the compiler's own headers, every include folder."""
    args = ["-x", "c++", f"-std={std}", *extra]
    if clang_include is not None:
        args += ["-isystem", str(clang_include)]
    args += [f"-I{d}" for d in include_dirs]
    return args


def parse_file(index: cindex.Index, path: Path, args: Sequence[str], header: bool) -> cindex.TranslationUnit:
    file_args = list(args)
    if header:
        file_args[1] = "c++-header"
    try:
        return index.parse(str(path), args=file_args, options=PARSE_OPTIONS)
    except cindex.TranslationUnitLoadError as exc:
        raise ParseError(f"{path}: libclang could not load the file ({exc})") from None
