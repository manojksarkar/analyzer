"""Server settings from environment variables. Secrets live only here, never in a file in the repository."""

from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ValidationError

from analyzer.config.errors import ConfigError
from analyzer.config.models import LlmServer, ServerConfig, Toolchain

PREFIX = "ANALYZER_"
LLM_VARS = {
    "ANALYZER_LLM_PROVIDER": "provider",
    "ANALYZER_LLM_BASE_URL": "base_url",
    "ANALYZER_LLM_MODEL": "model",
    "ANALYZER_LLM_API_KEY": "api_key",
    "ANALYZER_LLM_TIMEOUT_S": "timeout_s",
    "ANALYZER_LLM_MAX_IN_FLIGHT": "max_in_flight",
    "ANALYZER_LLM_PAUSE_S": "pause_s",
    "ANALYZER_LLM_HEADERS": "headers",
}
TOOLCHAIN_VARS = {
    "ANALYZER_LIBCLANG_PATH": "libclang_path",
    "ANALYZER_CLANG_INCLUDE": "clang_include",
    "ANALYZER_NODE_PATH": "node_path",
}
LLM_DEFAULTS: dict[str, object] = {
    "api_key": None,
    "timeout_s": 120.0,
    "max_in_flight": 4,
    "pause_s": 0.0,
    "headers": {},
}
TOOLCHAIN_DEFAULTS: dict[str, object] = {
    "libclang_path": None,
    "clang_include": None,
    "node_path": "node",
}


def server_from_env(env: Mapping[str, str]) -> ServerConfig:
    """The server settings. An empty variable counts as unset; an unknown `ANALYZER_` variable is refused,
    so a typo never passes silently. No LLM variable set means no LLM server: run with `--no-llm`."""
    ours = {k: v for k, v in env.items() if k.startswith(PREFIX) and v.strip() != ""}
    unknown = sorted(set(ours) - set(LLM_VARS) - set(TOOLCHAIN_VARS))
    if unknown:
        raise ConfigError(unknown[0], "unknown variable")
    llm = _section(LlmServer, ours, LLM_VARS, LLM_DEFAULTS) if set(ours) & set(LLM_VARS) else None
    toolchain = _section(Toolchain, ours, TOOLCHAIN_VARS, TOOLCHAIN_DEFAULTS)
    return ServerConfig(llm=llm, toolchain=toolchain)


def read_env_file(path: Path) -> dict[str, str]:
    """`KEY=VALUE` lines; blank lines and `#` lines are skipped, one pair of quotes is removed."""
    values: dict[str, str] = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not key.strip():
            raise ConfigError(None, f"{path}:{number}: expected KEY=VALUE")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _section[M: BaseModel](
    model: type[M], env: Mapping[str, str], names: Mapping[str, str], defaults: Mapping[str, object]
) -> M:
    data = dict(defaults) | {field: env[var] for var, field in names.items() if var in env}
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = str(first["loc"][0]) if first["loc"] else ""
        var = next((v for v, f in names.items() if f == field), field)
        raise ConfigError(var, _message(first["msg"], first["type"])) from None


def _message(msg: str, kind: str) -> str:
    return "not set" if kind == "missing" else msg
