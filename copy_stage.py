"""Write the latest stage's files into the aithon folder.

Run it in the analyzer folder, after `git fetch origin`:

    python copy_stage.py ..\\aithon

Every file of origin/aithon/build is written into the folder, over what is there. Nothing else in the
folder is touched (.git, .env, .venv stay as they are), and nothing is committed.
"""

import io
import subprocess
import sys
import tarfile
from pathlib import Path

BRANCH = "origin/aithon/build"
GIT = ["git", "-c", "core.autocrlf=false"]


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        print("usage: python copy_stage.py <the aithon folder>", file=sys.stderr)
        return 2
    log = [*GIT, "log", "-1", "--format=%s", BRANCH]
    message = subprocess.run(log, capture_output=True, text=True, check=False)
    if message.returncode != 0:
        print(f"error: no {BRANCH} here: run `git fetch origin` first", file=sys.stderr)
        return 1
    files = subprocess.run([*GIT, "archive", "--format=tar", BRANCH], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(files)) as archive:
        archive.extractall(sys.argv[1], filter="data")
    print(f"copied. commit message: {message.stdout.strip()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
