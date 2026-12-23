# Check

Read `AGENTS.md` first. Change no file and commit nothing: this task only checks that the repository works
on this machine. Skip a step whose part is not built yet, and say which were skipped.

1. `python -m pip install -r requirements.txt`. Nothing to install is fine.
2. `python -m pytest -q`. Every test passes; a skipped test must say why.
3. `ruff check .`, `ruff format --check .`, `mypy`. Each passes, or is missing on this machine.
4. `python -m analyzer config --config samples/sample.config.json` prints the settings, with no secret.
5. `python -m analyzer generate --source samples/SampleCppProject --config samples/sample.config.json --out out/check --no-llm`
   exits 0, and its `swe3:` line ends in `0 not drawn`.
6. When `web-app/` exists: in it, `npm run lint`, `npm test`, `npm run build` each pass; then
   `python -m analyzer serve --env-file .env` starts, and the web app at `http://127.0.0.1:8000` lets the
   admin from `.env` sign in.
7. Every command under `## Commands` in `AGENTS.md` runs, and every path under `## Layout` exists.

## Report

End with these five lines and nothing more:

```
TASK check: done | not done
TESTS: <passed> passed, <failed> failed, <skipped> skipped
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing, web lint ok|fail|not built
PROBLEM: <the first step that failed and its first error line, or the steps skipped, or none>
FILES: 0, 0
```
