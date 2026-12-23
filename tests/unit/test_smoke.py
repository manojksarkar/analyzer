import analyzer


def test_version_has_three_parts() -> None:
    parts = analyzer.__version__.split(".")
    assert len(parts) == 3
    assert all(part.isdigit() for part in parts)
