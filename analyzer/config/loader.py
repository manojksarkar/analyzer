"""Load the settings: the shipped document defaults, a project's config file over them, and the server
settings from the environment."""

import json
from collections.abc import Mapping
from importlib import resources
from pathlib import Path

from pydantic import ValidationError

from analyzer.config.env import server_from_env
from analyzer.config.errors import ConfigError
from analyzer.config.jsonc import parse_jsonc
from analyzer.config.models import Config, DocumentConfig


def load_config(project_config: Path, env: Mapping[str, str]) -> Config:
    """Every setting a run needs. Raises `ConfigError` naming the first bad key."""
    return Config(server=server_from_env(env), document=load_document_config(project_config))


def load_document_config(project_config: Path) -> DocumentConfig:
    merged = deep_merge(default_document_settings(), read_config_file(project_config))
    try:
        return DocumentConfig.model_validate(merged)
    except ValidationError as exc:
        first = exc.errors()[0]
        key = ".".join(str(part) for part in first["loc"])
        message = "not set" if first["type"] == "missing" else str(first["msg"])
        raise ConfigError(key, message) from None


def default_document_settings() -> dict[str, object]:
    text = resources.files("analyzer.config").joinpath("defaults.json").read_text(encoding="utf-8")
    return parse_jsonc(text)


def read_config_file(path: Path) -> dict[str, object]:
    try:
        return parse_jsonc(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(None, f"no config file at {path}") from None
    except (json.JSONDecodeError, ValueError) as exc:
        raise ConfigError(None, f"{path} is not valid JSON: {exc}") from None


def deep_merge(base: Mapping[str, object], override: Mapping[str, object]) -> dict[str, object]:
    """`override` wins; two objects under one key merge, anything else is replaced whole."""
    merged = dict(base)
    for key, value in override.items():
        current = merged.get(key)
        if isinstance(current, Mapping) and isinstance(value, Mapping):
            merged[key] = deep_merge(current, value)
        else:
            merged[key] = value
    return merged
