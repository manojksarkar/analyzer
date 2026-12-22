# Check

Read `AGENTS.md` first. Change no file and commit nothing: this task only checks that the repository works
on this machine.

Run each step from the repository folder, in order. Stop at the first step that fails.

1. `python -m pip install -r requirements.txt`. Nothing to install is fine.
2. `python -m pytest -q`. Every test passes; a skipped test must say why.
3. `ruff check .`, `ruff format --check .`, `mypy`. Each passes, or is missing on this machine.
4. `python -m analyzer generate --source samples/SampleCppProject --config samples/sample.config.json --out out/check --no-llm`.
   It exits 0, and its `swe3:` line ends in `0 not drawn`.
5. When `web-app/` exists:
   - `cd web-app`, `npm install` (or `node_modules` already there), `npm run lint`, `npm test`,
     `npm run build`. Each passes.
   - Back in the repository folder, `python -m analyzer serve --env-file .env` starts the server. Open
     `http://127.0.0.1:8000` in the browser and sign in with the admin from `.env`. The projects page shows.
     Stop the server.

Then print the report from `AGENTS.md`, with `TASK check`. `PROBLEM` is the step that failed and its first
error line.
