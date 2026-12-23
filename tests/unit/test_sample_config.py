from pathlib import Path

from analyzer.config import load_document_config

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def test_sample_config_loads() -> None:
    document = load_document_config(SAMPLES / "sample.config.json")
    assert list(document.layers) == ["Layer1"]


def test_every_sample_component_folder_exists() -> None:
    document = load_document_config(SAMPLES / "sample.config.json")
    root = SAMPLES / "SampleCppProject"
    missing = [
        f"{layer_name}/{folder}"
        for layer_name, layer in document.layers.items()
        for group in layer.groups.values()
        for folders in group.values()
        for folder in folders
        if not (root / layer.path / folder).is_dir()
    ]
    assert missing == []
