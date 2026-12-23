"""Parse every source file of every component, then each component header no source file includes."""

from pathlib import Path

from clang import cindex

from analyzer.config import DocumentConfig
from analyzer.config.models import Toolchain
from analyzer.model import Diagnostic, Model
from analyzer.parse.build import build_model
from analyzer.parse.extract import Accept, Extracted, extract
from analyzer.parse.layout import SourceLayout, build_layout
from analyzer.parse.tu import base_args, parse_file, use_toolchain


def parse_project(root: Path, document: DocumentConfig, toolchain: Toolchain) -> Model:
    layout = build_layout(root, document)
    use_toolchain(toolchain)
    index = cindex.Index.create()
    args = base_args(document.clang.std, document.clang.args, layout.include_dirs(), toolchain.clang_include)
    accept = _acceptor(layout)
    parts: list[Extracted] = []
    notes: list[Diagnostic] = []
    included: set[Path] = set()
    for path in layout.source_files():
        tu = parse_file(index, path, args, header=False)
        parts.append(extract(tu, accept))
        notes += _diagnostics(tu, layout)
        included |= {Path(inc.include.name).resolve() for inc in tu.get_includes()}
    for path in layout.header_files():
        if path.resolve() in included:
            continue
        tu = parse_file(index, path, args, header=True)
        parts.append(extract(tu, accept))
        notes += _diagnostics(tu, layout)
    return build_model(layout, parts, notes)


def _acceptor(layout: SourceLayout) -> Accept:
    cache: dict[str, str | None] = {}

    def accept(cursor: cindex.Cursor) -> str | None:
        file = cursor.location.file
        if file is None:
            return None
        name = str(file.name)
        if name not in cache:
            rel = layout.relative(name)
            cache[name] = rel if rel is not None and layout.component_of(rel) is not None else None
        return cache[name]

    return accept


def _diagnostics(tu: cindex.TranslationUnit, layout: SourceLayout) -> list[Diagnostic]:
    """libclang's errors and worse in files under the source root."""
    found: list[Diagnostic] = []
    for diag in tu.diagnostics:
        if diag.severity < cindex.Diagnostic.Error or diag.location.file is None:
            continue
        rel = layout.relative(str(diag.location.file.name))
        if rel is not None:
            found.append(Diagnostic(rel, int(diag.location.line), str(diag.spelling)))
    return found
