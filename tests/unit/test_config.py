import json
from pathlib import Path

import pytest

from analyzer.config import (
    ConfigError,
    banner,
    load_config,
    load_document_config,
    read_env_file,
    server_from_env,
)
from analyzer.config.jsonc import parse_jsonc
from analyzer.config.loader import deep_merge

REPO = Path(__file__).resolve().parents[2]
LAYERS = {"Layer1": {"path": "Layer1", "groups": {"My Sample": {"Lib": "Sample/Lib"}}}}
LLM_ENV = {
    "ANALYZER_LLM_PROVIDER": "openai",
    "ANALYZER_LLM_BASE_URL": "http://user:s3cret@llm.internal:8000/v1",
    "ANALYZER_LLM_MODEL": "m",
    "ANALYZER_LLM_API_KEY": "key-123",
}


def _project(tmp_path: Path, data: dict[str, object]) -> Path:
    path = tmp_path / "project.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_jsonc_comments_and_trailing_commas_are_accepted() -> None:
    text = '// head\n{"a": 1, /* note */ "b": [1, 2,],\n "c": {"d": 3,},}\n'
    assert parse_jsonc(text) == {"a": 1, "b": [1, 2], "c": {"d": 3}}


def test_jsonc_comment_markers_inside_strings_are_kept() -> None:
    text = '{"url": "http://x//y", "s": "/* not a comment */", "q": "a\\"//b", "t": ",]"}'
    assert parse_jsonc(text) == {"url": "http://x//y", "s": "/* not a comment */", "q": 'a"//b', "t": ",]"}


def test_jsonc_top_level_must_be_an_object() -> None:
    with pytest.raises(ValueError, match="object"):
        parse_jsonc("[1, 2]")


def test_deep_merge_keeps_unset_keys_and_replaces_lists() -> None:
    merged = deep_merge({"a": {"x": 1, "y": [1]}, "b": 2}, {"a": {"y": [2]}})
    assert merged == {"a": {"x": 1, "y": [2]}, "b": 2}


def test_project_settings_override_the_defaults_key_by_key(tmp_path: Path) -> None:
    document = load_document_config(_project(tmp_path, {"llm": {"batch_size": 3}, "layers": LAYERS}))
    assert document.llm.batch_size == 3
    assert document.llm.enabled is True
    assert document.clang.std == "c++14"


def test_one_folder_or_several_per_component(tmp_path: Path) -> None:
    layers = {"L": {"path": "L", "groups": {"G": {"One": "a", "Two": ["b", "c"]}}}}
    document = load_document_config(_project(tmp_path, {"layers": layers}))
    assert document.layers["L"].groups["G"] == {"One": ("a",), "Two": ("b", "c")}


def test_a_missing_required_key_is_named(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as err:
        load_document_config(_project(tmp_path, {}))
    assert str(err.value) == "config key 'layers': not set"


def test_an_unknown_key_is_named(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as err:
        load_document_config(_project(tmp_path, {"layers": LAYERS, "llm": {"batchsize": 2}}))
    assert err.value.key == "llm.batchsize"


def test_a_file_that_is_not_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_document_config(path)


def test_no_llm_variables_means_no_llm_server() -> None:
    server = server_from_env({"PATH": "/bin", "ANALYZER_LLM_API_KEY": ""})
    assert server.llm is None
    assert server.toolchain.node_path == "node"


def test_llm_server_from_the_environment() -> None:
    server = server_from_env(LLM_ENV | {"ANALYZER_LLM_TIMEOUT_S": "30"})
    assert server.llm is not None
    assert (server.llm.provider, server.llm.model, server.llm.timeout_s) == ("openai", "m", 30.0)
    assert server.llm.max_in_flight == 4


def test_a_missing_llm_variable_is_named() -> None:
    env = {k: v for k, v in LLM_ENV.items() if k != "ANALYZER_LLM_MODEL"}
    with pytest.raises(ConfigError) as err:
        server_from_env(env)
    assert str(err.value) == "config key 'ANALYZER_LLM_MODEL': not set"


@pytest.mark.parametrize(
    ("var", "value"),
    [
        ("ANALYZER_LLM_PROVIDER", "gpt"),
        ("ANALYZER_LLM_TIMEOUT_S", "soon"),
        ("ANALYZER_LLM_TIMEOUT_S", "0"),
        ("ANALYZER_LLM_MAX_IN_FLIGHT", "0"),
        ("ANALYZER_LLM_HEADERS", "not-json"),
        ("ANALYZER_LLM_HEADERS", "[1, 2]"),
    ],
)
def test_a_bad_llm_value_is_named(var: str, value: str) -> None:
    with pytest.raises(ConfigError) as err:
        server_from_env(LLM_ENV | {var: value})
    assert err.value.key == var


def test_an_unknown_analyzer_variable_is_refused() -> None:
    with pytest.raises(ConfigError) as err:
        server_from_env({"ANALYZER_LLM_MODLE": "m"})
    assert err.value.key == "ANALYZER_LLM_MODLE"


def test_env_file_skips_comments_and_strips_quotes(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text('# c\n\nA=1\nB="two words"\nC=\n', encoding="utf-8")
    assert read_env_file(path) == {"A": "1", "B": "two words", "C": ""}


def test_env_file_line_without_equals_is_refused(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text("JUSTAKEY\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=":1: expected KEY=VALUE"):
        read_env_file(path)


def test_banner_never_shows_a_secret(tmp_path: Path) -> None:
    config = load_config(_project(tmp_path, {"layers": LAYERS}), LLM_ENV)
    text = banner(config)
    assert "key-123" not in text
    assert "s3cret" not in text
    assert "api_key=***" in text
    assert "user:***@llm.internal:8000" in text
    assert "layer Layer1: path=Layer1 groups=1 components=1" in text


def test_the_shipped_env_example_loads() -> None:
    server = server_from_env(read_env_file(REPO / ".env.example"))
    assert server.llm is not None
    assert server.llm.api_key is None
