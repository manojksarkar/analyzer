# 0.2 Config loader

**Release:** R0 · **Depends on:** 0.1 · **Covers:** F-02 · **Estimate:** 3 days

## Goal
Load the two config files — server settings and document settings — strictly, with JSONC support,
project overrides for document settings only, and a startup banner that never shows a secret.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`, row "Config"
- `OLD_REPO/engine/config/config.local.json.example`, `OLD_REPO/engine/config/config.defaults.json.example`
- `OLD_REPO/project-context/CLI_AND_CONFIG.md` section 6 (what each block holds)

## Files
- create `analyzer/config/__init__.py`, `analyzer/config/models.py`, `analyzer/config/loader.py`, `analyzer/config/jsonc.py`
- create `config/config.defaults.json` (tracked), `config/config.local.json.example` (tracked)
- create `tests/unit/test_config.py`

## Steps
1. `jsonc.py`: `parse_jsonc(text: str) -> dict[str, object]` strips `//` and `/* */` comments outside strings and
   trailing commas, then `json.loads`.
2. `models.py`: pydantic v2 models with `extra='forbid'`. `ServerConfig` blocks: `db` (url), `auth`
   (secret_key, session_hours=10), `llm_server` (provider, base_url, model, api_key, timeout_s, max_in_flight),
   `llvm` (lib_path, include_path), `arm_compiler` (optional path), `repositories` (local_roots), `paths`
   (workspaces), `workers` (count). `DocumentConfig` blocks: `clang`, `views`, `llm`, `docx`, `layers`.
   Copy the meaning of each block from OLD_REPO; drop what GROUND_RULES does not name.
3. `loader.py`: `load_config(server_path: Path, document_path: Path, project_overrides: Mapping[str, object] | None = None) -> Config`.
   Overrides merge deep into the document settings only; an override key under a server block raises `ConfigError`.
4. `ConfigError(key: str, message: str)`; its `str()` is `config key '<dotted.key>': <message>`. Convert every
   pydantic validation error into one `ConfigError` naming the first failing key.
5. Environment variables `ANALYZER_DB_URL` and `ANALYZER_LLM_API_KEY` override the matching server keys.
6. `banner(config: Config) -> str`: one line per block with its key values; secrets (`secret_key`,
   `api_key`, any URL password) printed as `***`.

## Do not
- give a default to a required key. Defaults only where this prompt states one.
- read config from any other place (no current-directory search).

## Passing criteria
1. `pytest tests/unit/test_config.py -q` passes with tests for: comments and trailing commas parsed; a comment marker inside a string kept;
   a missing required key names it; an unknown key names it; a server key in project overrides is refused;
   a document override is applied deep; environment overrides applied; banner hides every secret.
2. A test loads `config/config.local.json.example` and `config/config.defaults.json` together without error.
3. `mypy analyzer` passes.
