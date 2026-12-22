# AIthon flow

## Where things are

- **This branch, `aithon/transfer`:** `FLOW.md` (this file), `AGENTS.md`, `prompts/` (the tasks, and
  their status in `prompts/README.md`), `samples/` (the test project; task 03 copies it in).
- **Inside, a new, empty folder `aithon`:** the repository. Code mate writes all the code and makes every
  commit. It has no origin until the end.
- **Code mate reads:** `AGENTS.md` in the repository, the prompt from this folder, and the analyzer folder
  where a prompt names a file there.
- **Keep any older AIthon folder out of VS Code's workspace,** so Code mate never reads it.

## Each task

1. Here: `git fetch origin`, `git pull`. New prompts and statuses arrive.
2. Open `prompts/README.md`: take the task marked **next**.
3. Open the `aithon` folder in VS Code. Tell Code mate:
   `Read AGENTS.md, then do <this folder>\prompts\<the task's file>`
   (task 00: `Read <this folder>\prompts\00-setup.md and do it`).
4. Code mate builds, tests, commits, and prints a 5-line report.
5. Type the 5 lines back in the chat. The status is updated here, with the next prompt or a fix.

Run `prompts/check.md` the same way whenever something looks wrong.

## At the end, by 2027-01-04

- **Code mate:** the benchmark with the internal LLM: `python tools/benchmark.py --real --env-file .env`.
- **The team:** the impact numbers in `docs/IMPACT.md`: documents made, review rounds, findings closed.
- **You:**
  - the demo video, 3 minutes at most;
  - push the `aithon` folder to the AIthon GitHub repository: in it, `git remote add origin <URL>`, then
    `git push -u origin main`;
  - tell the organisers: outside help was used (prompts, direction), and the project already existed.
