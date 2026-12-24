"""The sample project, parsed and derived the same way for every test and for `tools/update_golden.py`."""

from pathlib import Path
from typing import Any

from analyzer.config import DocumentConfig, load_document_config
from analyzer.config.models import Toolchain
from analyzer.derive import Derived, derive
from analyzer.model import Model
from analyzer.parse import parse_project
from analyzer.parse.layout import component_groups
from analyzer.snapshot import snapshot

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
SAMPLE_ROOT = SAMPLES / "SampleCppProject"
GOLDEN = Path(__file__).resolve().parent / "golden"
# Fixed, so a machine's own toolchain settings (ANALYZER_CLANG_INCLUDE) never change what a test sees.
TOOLCHAIN = Toolchain(libclang_path=None, clang_include=None, node_path="node")


def sample_document() -> DocumentConfig:
    return load_document_config(SAMPLES / "sample.config.json")


def parse_sample() -> Model:
    return parse_project(SAMPLE_ROOT, sample_document(), TOOLCHAIN)


def derive_sample(model: Model) -> Derived:
    return derive(model, component_groups(sample_document()))


def sample_snapshot() -> dict[str, Any]:
    """What `tests/golden/sample.json` holds."""
    model = parse_sample()
    return snapshot(model, derive_sample(model))
