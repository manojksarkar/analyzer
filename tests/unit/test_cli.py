import os
from pathlib import Path

import pytest

from analyzer import __version__
from analyzer.cli.main import EXIT_OK, EXIT_USAGE, main

SAMPLE_CONFIG = Path(__file__).resolve().parents[2] / "samples" / "sample.config.json"


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """The machine's own ANALYZER_ variables never reach a test."""
    for name in list(os.environ):
        if name.startswith("ANALYZER_"):
            monkeypatch.delenv(name)


def test_version_is_printed(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == EXIT_OK
    assert capsys.readouterr().out.strip() == f"analyzer {__version__}"


def test_config_prints_the_settings(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["config", "--config", str(SAMPLE_CONFIG)]) == EXIT_OK
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 5
    assert lines[0] == "llm server: none (run with --no-llm)"
    assert lines[-1] == "layer Layer1: path=Layer1 groups=6 components=11"


def test_env_file_values_reach_the_settings(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "ANALYZER_LLM_PROVIDER=ollama\nANALYZER_LLM_BASE_URL=http://h:11434\nANALYZER_LLM_MODEL=model-x\n"
        "ANALYZER_LLM_API_KEY=k-secret\n",
        encoding="utf-8",
    )
    assert main(["--env-file", str(env_file), "config", "--config", str(SAMPLE_CONFIG)]) == EXIT_OK
    out = capsys.readouterr().out
    assert "provider=ollama" in out
    assert "model=model-x" in out
    assert "k-secret" not in out


def test_a_bad_setting_exits_2_and_names_the_key(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = tmp_path / "p.json"
    config.write_text('{"layers": {}}', encoding="utf-8")
    assert main(["config", "--config", str(config)]) == EXIT_USAGE
    assert "error: config key 'layers'" in capsys.readouterr().err


def test_a_missing_env_file_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["--env-file", str(tmp_path / "none"), "config", "--config", str(SAMPLE_CONFIG)]
    assert main(argv) == EXIT_USAGE
    assert "no env file at" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv", [[], ["config"], ["nonsense"], ["--no-such-option"], ["config", "--config", "x", "--bogus"]]
)
def test_bad_usage_exits_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(argv)
    assert stop.value.code == EXIT_USAGE
