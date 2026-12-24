import json
import os
from pathlib import Path

import pytest

from analyzer import __version__
from analyzer.cli import main as cli
from analyzer.cli.main import EXIT_FAILED, EXIT_OK, EXIT_USAGE, main
from analyzer.parse import ParseError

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
    assert capsys.readouterr().err == f"error: no env file at {tmp_path / 'none'}\n"


@pytest.mark.parametrize(
    "argv", [[], ["config"], ["nonsense"], ["--no-such-option"], ["config", "--config", "x", "--bogus"]]
)
def test_bad_usage_exits_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(argv)
    assert stop.value.code == EXIT_USAGE


def _tiny_project(tmp_path: Path) -> tuple[Path, Path]:
    source = tmp_path / "src"
    (source / "L" / "Lib").mkdir(parents=True)
    code = "int g_x;\nint add(int a, int b) { return a + b; }\n"
    (source / "L" / "Lib" / "Lib.cpp").write_text(code, encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text('{"layers": {"L": {"path": "L", "groups": {"G": {"Lib": "Lib"}}}}}', encoding="utf-8")
    return source, config


def test_model_writes_the_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, config = _tiny_project(tmp_path)
    out = tmp_path / "out" / "model.json"
    assert main(["model", "--source", str(source), "--config", str(config), "--out", str(out)]) == EXIT_OK
    data = json.loads(out.read_text(encoding="utf-8"))
    assert sorted(data) == ["diagnostics", "functions", "globals", "units"]
    add = data["functions"]["L.Lib|Lib|add(int, int)"]
    assert add["lines"] == ["L/Lib/Lib.cpp", 2, 2]
    assert (add["interface_id"], add["printed_name"], add["direction"]) == ("PIF_L_G_LIB_01", "add", "Out")
    assert data["globals"]["L.Lib|Lib|g_x"] == {
        "interface_id": "PIF_L_G_LIB_02",
        "published": False,
        "type": "int",
        "line": ["L/Lib/Lib.cpp", 1],
    }
    assert b"\r" not in out.read_bytes()
    assert str(tmp_path) not in out.read_text(encoding="utf-8")
    assert "parsed: 1 functions (0 published), 1 globals, 0 errors in the code" in capsys.readouterr().out


def test_model_without_a_source_folder_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _source, config = _tiny_project(tmp_path)
    missing = tmp_path / "nowhere"
    argv = ["model", "--source", str(missing), "--config", str(config), "--out", str(tmp_path / "m.json")]
    assert main(argv) == EXIT_USAGE
    assert f"error: no source folder at {missing}" in capsys.readouterr().err


def test_a_file_libclang_cannot_load_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(*_args: object) -> None:
        raise ParseError("L/Lib/Lib.cpp: libclang could not load the file")

    monkeypatch.setattr(cli, "parse_project", refuse)
    source, config = _tiny_project(tmp_path)
    argv = ["model", "--source", str(source), "--config", str(config), "--out", str(tmp_path / "m.json")]
    assert main(argv) == EXIT_FAILED
    assert "error: L/Lib/Lib.cpp: libclang could not load the file" in capsys.readouterr().err
