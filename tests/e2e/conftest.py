import pytest

from analyzer.derive import Derived
from analyzer.model import Model
from tests.sample_run import derive_sample, parse_sample


@pytest.fixture(scope="session")
def sample_model() -> Model:
    """The sample project, parsed once per test session."""
    return parse_sample()


@pytest.fixture(scope="session")
def sample_derived(sample_model: Model) -> Derived:
    return derive_sample(sample_model)
