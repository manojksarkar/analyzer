# 02 Settings

Read `AGENTS.md` first.

## Goal

Two kinds of settings, kept apart:

- **Server settings** (LLM server, toolchain) come only from environment variables, or from an env file
  given on the command line. Keys and passwords never live in a file in the repository.
- **Document settings** (how the code is read, the components, the Word files' standard text) come from
  a project's config file in JSONC (JSON with comments), merged over shipped defaults.

A bad setting is refused with an error that names it.

## Build

Package `analyzer/config/`:

- `errors.py`: `ConfigError(key, message)`. `str()` gives `config key '<key>': <message>`, or
  `config: <message>` when there is no key. `key` is a dotted path in the document settings
  (`layers.Layer1.path`) or an environment variable name.
- `jsonc.py`: `parse_jsonc(text) -> dict`. Accepts `//` and `/* */` comments and trailing commas, but
  never touches them inside strings. The top level must be an object, else `ValueError`.
- `models.py`: pydantic models, every one `extra="forbid"` and frozen:
  - `DocumentConfig`:
    - `clang`: `std` (str), `args` (list of str).
    - `llm`: `enabled` (bool), `batch_size` (int, 1 to 64).
    - `files`: `skip_names` (list of str): a file whose name contains one of these, in any case, is not
      read.
    - `docx`: `project`, `purpose`, `scope` (str), `terms` (str to str).
    - `swe4`: `eval_equipment`, `test_platform`, `test_environment`, `priority`, `purpose`, `scope` (str).
    - `layers`: at least one; layer name to `{path, groups, ranges}`. `path` is relative to the source
      root. `groups`: at least one; group name to component name to its folder, given as one string or
      a list of strings (at least one), relative to the layer path. `ranges`: type name to Data Range
      text, default empty.
  - `ServerConfig`: `llm` (an `LlmServer`, or none) and `toolchain`.
    - `LlmServer`: `provider` (one of `ollama`, `openai`, `anthropic`, `standin`), `base_url`, `model`,
      `api_key` (a secret, optional), `timeout_s` (> 0, default 120), `max_in_flight` (1 to 64, default 4),
      `pause_s` (>= 0, default 0), `headers` (str to str, default empty; given as one JSON object in a
      single variable).
    - `Toolchain`: `libclang_path` (optional path), `clang_include` (optional path), `node_path`
      (default `node`).
  - `Config`: `server` and `document`.
- `defaults.json` (JSONC, shipped inside the package, read with `importlib.resources`): every document
  setting except `layers`, each block with a comment:
  - `clang`: `std` `c++14`, `args` empty.
  - `llm`: enabled, `batch_size` 8.
  - `files.skip_names`: `["emul"]`.
  - `docx`: `project` "the software", `terms` empty; a `purpose` and a `scope` sentence that use
    `{project}`.
  - `swe4`: `eval_equipment` "Emulator", `test_platform` "VectorCAST", `test_environment` "Emulator",
    `priority` "Medium", and a `purpose` and `scope` sentence that use `{project}`.
- `loader.py`: `load_config(project_config: Path, env: Mapping[str, str]) -> Config` and
  `load_document_config(path)`. The project file is merged over the defaults key by key: two objects
  under one key merge, anything else (a list, a value) replaces whole. A missing file, a file that is not
  JSONC, a missing key and an unknown key each raise `ConfigError`; for a missing key the message is
  `not set`.
- `env.py`:
  - `server_from_env(env) -> ServerConfig`. The variables:
    - LLM: `ANALYZER_LLM_PROVIDER`, `_BASE_URL`, `_MODEL`, `_API_KEY`, `_TIMEOUT_S`, `_MAX_IN_FLIGHT`,
      `_PAUSE_S`, `_HEADERS`.
    - Toolchain: `ANALYZER_LIBCLANG_PATH`, `ANALYZER_CLANG_INCLUDE`, `ANALYZER_NODE_PATH`.
  - An empty variable counts as unset. An unknown variable starting with `ANALYZER_` is refused, so a typo
    never passes silently. No LLM variable set: no LLM server (`llm` is none). Some set but one required
    missing: `ConfigError` naming that variable, message `not set`.
  - `read_env_file(path) -> dict`: `KEY=VALUE` lines; blank lines and `#` lines skipped; one pair of
    matching quotes around a value removed; a line without `=` raises `ConfigError` with `<path>:<line>`.
- `banner.py`: `banner(config) -> str`, one line per block, for the start of every run's output:
  - `llm server: provider=... url=... model=... api_key=*** timeout=...s in_flight=... pause=...s
    headers=<names or none>`, or `llm server: none (run with --no-llm)`.
  - `toolchain: libclang=<path or bundled> clang_include=<path or none> node=<path>`
  - `clang: std=... args=<count>`
  - `llm: enabled=true|false batch_size=...`
  - `layer <name>: path=... groups=<count> components=<count>`, one per layer, sorted.
  - A secret is never shown: the API key prints as `***`, and a password inside a URL as `***`.
- `__init__.py` exports `Config`, `ConfigError`, `DocumentConfig`, `ServerConfig`, `banner`,
  `load_config`, `load_document_config`, `read_env_file`, `server_from_env`.

`.env.example` at the root: every `ANALYZER_` variable above, each with a comment and no secret value
(`ANALYZER_LLM_API_KEY=` empty), the provider choices listed, `ANALYZER_NODE_PATH=node`. It must load with
`read_env_file` and `server_from_env`.

`AGENTS.md`, `## Layout`: add `analyzer/config/` (the settings: environment, JSONC, defaults) and
`.env.example` (every server setting, with no value).

## Reference

In the analyzer folder, `engine/core/config.py` strips JSONC comments and trailing commas
(`_strip_json_comments`, `_strip_trailing_commas`): the same job as `jsonc.py` here. Its settings are laid
out differently; build them as above.

## Tests

`tests/unit/test_config.py`:

- JSONC: comments and trailing commas are accepted; `//` and `/*` inside a string are kept; a top level
  that is not an object is refused.
- Merge: unset keys are kept, lists are replaced whole; a project's setting wins key by key.
- A component given as one folder and as a list of folders.
- A missing required key and an unknown key are each named in the error; a file that is not JSON is
  refused.
- No LLM variable: no server. All LLM variables: the server's values. One required LLM variable missing:
  named. A bad value (`ANALYZER_LLM_PROVIDER=gpt`, `ANALYZER_LLM_TIMEOUT_S=0`,
  `ANALYZER_LLM_MAX_IN_FLIGHT=0`, `ANALYZER_LLM_HEADERS=not-json`): named. An unknown `ANALYZER_` variable:
  refused.
- Env file: comments skipped, quotes removed; a line without `=` refused.
- The banner shows neither the API key nor a URL password.
- The shipped `.env.example` loads.

## Done when

- `python -m pytest -q` passes, with every case above.
- The checks pass, or are missing.

## Commit

`feat(config): server settings from the environment, document settings from JSONC`

## Report

End with these five lines and nothing more (a check not installed here is `missing`):

```
TASK 02: done | not done
TESTS: <passed> passed, <failed> failed, <skipped> skipped
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing
PROBLEM: <the first error, one line, or none>
FILES: <how many created>, <how many changed>
```
