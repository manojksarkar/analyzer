"""The sample project, parsed the same way for every test that needs it."""

from pathlib import Path

from analyzer.config import load_document_config
from analyzer.config.models import Toolchain
from analyzer.model import Model
from analyzer.parse import parse_project

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
SAMPLE_ROOT = SAMPLES / "SampleCppProject"
# Fixed, so a machine's own toolchain settings (ANALYZER_CLANG_INCLUDE) never change what a test sees.
TOOLCHAIN = Toolchain(libclang_path=None, clang_include=None, node_path="node")


def parse_sample() -> Model:
    return parse_project(SAMPLE_ROOT, load_document_config(SAMPLES / "sample.config.json"), TOOLCHAIN)
