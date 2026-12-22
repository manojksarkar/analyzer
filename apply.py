"""Apply one patch set to the AIthon repository, under your name, keeping each commit's date.

    python apply.py "Your Name" "your.email@company.com" patches/02-web-foundation [--repo ..\\aithon]

Run it from this folder (the transfer checkout), or pass --repo. The AIthon repository must be clean and at
the state the patch set starts from: BASE_TREE in the patch folder names it, by content. After the last
commit its content must equal END_TREE. If either does not hold, nothing is left half done.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

FROM_LINE = re.compile(rb"^From: .*$", re.MULTILINE)


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if check and done.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{done.stderr.decode(errors='replace').strip()}")
    return done.stdout.decode(errors="replace").strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name")
    parser.add_argument("email")
    parser.add_argument("patches", type=Path)
    parser.add_argument("--repo", type=Path, default=Path("..") / "aithon")
    args = parser.parse_args()
    repo, folder = args.repo.resolve(), args.patches.resolve()

    patches = sorted(folder.glob("*.patch"))
    if not patches:
        sys.exit(f"no .patch files in {folder}")
    base = (folder / "BASE_TREE").read_text(encoding="ascii").strip()
    end = (folder / "END_TREE").read_text(encoding="ascii").strip()
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        sys.exit(f"{repo} has uncommitted changes: commit or stash them first")
    if git(repo, "rev-parse", "HEAD^{tree}") != base:
        sys.exit(
            f"{repo} is not at the state this patch set starts from.\n"
            "Apply the earlier patch sets first, in order (or the set was already applied)."
        )

    before = git(repo, "rev-parse", "HEAD")
    identity = f"From: {args.name} <{args.email}>".encode()
    with tempfile.TemporaryDirectory() as work:
        renamed = []
        for patch in patches:
            text = FROM_LINE.sub(lambda _: identity, patch.read_bytes(), count=1)
            out = Path(work) / patch.name
            out.write_bytes(text)
            renamed.append(str(out))
        done = subprocess.run(
            ["git", "-C", str(repo), "-c", f"user.name={args.name}", "-c", f"user.email={args.email}",
             "-c", "core.autocrlf=false", "am", "--committer-date-is-author-date",
             *renamed],
            capture_output=True,
            check=False,
        )  # fmt: skip
    if done.returncode != 0:
        git(repo, "am", "--abort", check=False)
        git(repo, "reset", "--hard", before)
        sys.exit("a patch did not apply; nothing was changed:\n" + done.stderr.decode(errors="replace"))
    if git(repo, "rev-parse", "HEAD^{tree}") != end:
        git(repo, "reset", "--hard", before)
        sys.exit("the result does not match END_TREE; nothing was changed")

    print(f"{len(patches)} commits applied to {repo}:")
    print(git(repo, "log", "--format=%h %ad %an  %s", "--date=format:%Y-%m-%d %H:%M", f"{before}..HEAD"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
