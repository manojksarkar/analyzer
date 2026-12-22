# AIthon flow

## Where things are

- **This branch, `aithon/transfer`:** `FLOW.md` (this file), `AGENTS.md`, `prompts/` (the tasks, and
  their status in `prompts/README.md`).
- **Inside, your AIthon folder:** the repository. Code mate writes the code and makes the commits.
- **Code mate reads:** `AGENTS.md` in the repository, the prompt from this folder, and the analyzer folder
  for how things are done there.

## Each task

1. Here: `git fetch origin`, `git pull`. New prompts and statuses arrive.
2. Open `prompts/README.md`: take the task marked **next**.
3. Open your AIthon folder in VS Code. Tell Code mate:
   `Read AGENTS.md, then do <this folder>\prompts\<the task's file>`
4. Code mate builds, tests, commits, and prints a 5-line report.
5. Type the 5 lines back in the chat. The status is updated here, with the next prompt or a fix.

The first task is `00-setup.md`: Code mate copies `AGENTS.md` in and commits it. Run `check.md` the same
way whenever something looks wrong.

## At the end, by 2027-01-04

- **Code mate:** the benchmark with the internal LLM: `python tools/benchmark.py --real --env-file .env`.
- **The team:** the impact numbers in `docs/IMPACT.md`: documents made, review rounds, findings closed.
- **You:**
  - the demo video, 3 minutes at most;
  - push the AIthon folder to the AIthon GitHub repository (it has no origin until then): in the AIthon
    folder, `git remote add origin <AIthon repository URL>`, then `git push -u origin main`;
  - tell the organisers: outside help was used (prompts, direction), the project already existed, and
    the engine was built outside on 21 and 22 December.

## Only if the AIthon folder must be made again

`python rename.py "Your Name" "your email" aithon.bundle ..\aithon`
