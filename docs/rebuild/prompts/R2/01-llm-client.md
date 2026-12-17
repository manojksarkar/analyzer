# 2.1 LLM client and stand-in

**Release:** R2 · **Depends on:** 0.2 · **Covers:** F-08 · **Estimate:** 4 days

## Goal
One LLM client for three providers (Ollama, OpenAI-compatible, Anthropic) with structured JSON answers
checked against a schema, and a deterministic stand-in LLM that every later test uses.

## Context — read first
- `analyzer/config/models.py` (`llm_server`, `llm`)
- `OLD_REPO/engine/llm_core/client.py`, `structured_output.py`, `think.py`, `budget.py` (reference)
- `OLD_REPO/project-context/RISKS_DECISIONS_LESSONS.md` section 17 ("Fail loud on config errors", "One token budget")

## Files
- create `analyzer/llm/__init__.py`, `types.py`, `client.py`, `providers/ollama.py`, `providers/openai_compat.py`,
  `providers/anthropic.py`, `budget.py`, `standin.py`
- add `httpx` to runtime dependencies (already a dev dependency)
- create `tests/unit/test_llm_client.py`

## Steps
1. `types.py`: `LlmRequest(task: str, system: str, user: str, schema: dict | None, max_output_tokens: int)`,
   `LlmResponse(text: str, data: dict | None, input_tokens: int, output_tokens: int, seconds: float, provider: str, model: str)`.
2. Each provider maps a request to its HTTP API with `httpx` (timeout from config). With a schema: ask for JSON
   (provider's JSON mode where it exists), strip `<think>...</think>` and code fences, parse, validate with `jsonschema`.
   An invalid answer is retried once with the validation error appended; then `LlmFormatError`.
3. Retries: on timeouts, 429, 500, 502, 503, 504, up to 3 attempts with backoff 2, 4, 8 s (+ jitter); honour
   `Retry-After` up to 120 s. Other 4xx fail at once with `LlmRequestError` naming status and the first 200 characters of the body.
4. `budget.py`: `fit(request, max_context_tokens) -> LlmRequest`: trims the user section that the request marks trimmable;
   token count estimated as characters / 3.5 unless `tiktoken` is installed.
5. `standin.py`: an OpenAI-compatible HTTP server (FastAPI, run in a thread for tests) that answers deterministically from the
   prompt: for a schema, it fills every required string with `<field> of <id>` using the ids found in the prompt; configurable
   delay and error injection (status code every Nth call).
6. Never log the API key or full prompts above `DEBUG`.

## Do not
- add a second HTTP client anywhere else.
- fall back to a default provider or model.

## Passing criteria
1. `pytest tests/unit/test_llm_client.py -q` passes, using the stand-in, with tests for: each provider's request shape (recorded,
   compared with a fixture); JSON answer validated; one retry on an invalid answer then failure; 503 retried; 400 not retried;
   `Retry-After` honoured (use a fake clock); think-blocks stripped; the API key absent from captured logs.
2. The stand-in returns the same answer for the same prompt every time (test).
3. `mypy analyzer` passes.
