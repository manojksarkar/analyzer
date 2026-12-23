import pytest

from analyzer.model import Model
from tests.sample_run import parse_sample


@pytest.fixture(scope="session")
def sample_model() -> Model:
    """The sample project, parsed once per test session."""
    return parse_sample()
