"""Which file belongs to which component, and which files are read.

A file belongs to the component whose folder holds it; when folders nest, the deepest one wins. A file
outside every component folder is read for its declarations but documents nothing.
"""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from analyzer.config import DocumentConfig
from analyzer.model import HEADER_SUFFIXES, SOURCE_SUFFIXES, component_id


@dataclass(frozen=True, slots=True)
class SourceLayout:
    root: Path
    folders: tuple[tuple[str, str], ...]
    """(root-relative folder, component id), deepest folder first."""
    skip_names: tuple[str, ...] = ()

    def component_of(self, rel_path: str) -> str | None:
        """The component id of a root-relative `/` path, or None."""
        for folder, component in self.folders:
            if rel_path.startswith(folder + "/"):
                return component
        return None

    def relative(self, path: str | Path) -> str | None:
        """`path` relative to the root with `/`, or None when it lies outside the root."""
        resolved = Path(path).resolve()
        if not resolved.is_relative_to(self.root):
            return None
        return resolved.relative_to(self.root).as_posix()

    def source_files(self) -> list[Path]:
        """Every C++ source file of every component, sorted."""
        return sorted((f for f in self._component_files() if f.suffix.lower() in SOURCE_SUFFIXES), key=_order)

    def header_files(self) -> list[Path]:
        return sorted((f for f in self._component_files() if f.suffix.lower() in HEADER_SUFFIXES), key=_order)

    def include_dirs(self) -> list[Path]:
        """The root and every folder under it, so `#include "Name.h"` resolves from anywhere."""
        return [self.root, *sorted((d for d in self.root.rglob("*") if d.is_dir()), key=_order)]

    def _component_files(self) -> set[Path]:
        files: set[Path] = set()
        for folder, _component in self.folders:
            files.update(p for p in (self.root / folder).rglob("*") if p.is_file() and not self._skipped(p))
        return files

    def _skipped(self, path: Path) -> bool:
        name = path.name.lower()
        return any(part.lower() in name for part in self.skip_names)


def _order(path: Path) -> str:
    """Sort by the `/` path, case and all: a Windows path compares without case, a Linux one with it,
    and the order must be the same on both."""
    return path.as_posix()


def component_groups(document: DocumentConfig) -> dict[str, tuple[str, str]]:
    """Component id -> (layer, group)."""
    return {
        component_id(layer_name, component_name): (layer_name, group_name)
        for layer_name, layer in document.layers.items()
        for group_name, components in layer.groups.items()
        for component_name in components
    }


def build_layout(root: Path, document: DocumentConfig) -> SourceLayout:
    entries: list[tuple[str, str]] = []
    for layer_name, layer in sorted(document.layers.items()):
        for _group, components in sorted(layer.groups.items()):
            for component_name, folders in sorted(components.items()):
                component = component_id(layer_name, component_name)
                entries += [(str(PurePosixPath(layer.path) / folder), component) for folder in folders]
    entries.sort(key=lambda entry: (-entry[0].count("/"), entry[0]))
    return SourceLayout(root=root.resolve(), folders=tuple(entries), skip_names=document.files.skip_names)
