# AIthon flow

## Where things are

- **`aithon/build`:** the code, one stage at a time, each stage checked (tests, ruff, mypy) before it is
  pushed. The stages follow the plan in `prompts/`.
- **`aithon/transfer`, this branch:** `FLOW.md`, `copy_stage.py`, `prompts/`, `samples/`.
- **Inside, the folder `aithon`:** the repository. You copy each stage into it and commit it there.

## Each stage

A new stage is pushed only after you have reviewed the one before, so the latest code is always one stage.

1. In the analyzer folder (on this branch): `git fetch origin`, `git pull`.
2. Still there, copy the latest code in: `python copy_stage.py ..\aithon`. It prints the commit message.
3. In the `aithon` folder: `git add -A`, `git commit -m "<the message it printed>"`.

The script writes every file of `origin/aithon/build` into the folder, over what is there, and touches
nothing else (`.git`, `.env`, `.venv` stay). When a stage removes a file, the stage says so.

## At the end, by 2027-01-04

- The benchmark with the internal LLM: `python tools/benchmark.py --real --env-file .env`.
- The impact numbers from the team.
- The demo video, 3 minutes at most.
- Push the `aithon` folder to the AIthon GitHub repository: `git remote add origin <URL>`, then
  `git push -u origin main`.
