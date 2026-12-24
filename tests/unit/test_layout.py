from pathlib import Path

from analyzer.config import load_document_config
from analyzer.parse.layout import SourceLayout, build_layout, component_groups

CONFIG = """{
  "files": {"skip_names": ["emul"]},
  "layers": {"L": {"path": "L", "groups": {"G": {"Outer": "Outer", "Inner": "Outer/Inner"}}}}
}"""


def _layout(tmp_path: Path) -> SourceLayout:
    for name in ("Outer/a.cpp", "Outer/Inner/b.cpp", "Outer/Inner/b.H", "Outer/SigEMUL.cpp", "Outer/c.txt"):
        path = tmp_path / "src" / "L" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text(CONFIG, encoding="utf-8")
    return build_layout(tmp_path / "src", load_document_config(config))


def test_the_deepest_folder_wins(tmp_path: Path) -> None:
    layout = _layout(tmp_path)
    assert layout.component_of("L/Outer/a.cpp") == "L.Outer"
    assert layout.component_of("L/Outer/Inner/b.cpp") == "L.Inner"
    assert layout.component_of("L/Other/d.cpp") is None


def test_skipped_names_and_suffixes_in_any_case(tmp_path: Path) -> None:
    layout = _layout(tmp_path)
    assert [layout.relative(p) for p in layout.source_files()] == ["L/Outer/Inner/b.cpp", "L/Outer/a.cpp"]
    assert [layout.relative(p) for p in layout.header_files()] == ["L/Outer/Inner/b.H"]


def test_each_component_knows_its_layer_and_group(tmp_path: Path) -> None:
    config = tmp_path / "config.json"
    config.write_text(CONFIG, encoding="utf-8")
    assert component_groups(load_document_config(config)) == {"L.Outer": ("L", "G"), "L.Inner": ("L", "G")}
