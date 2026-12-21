"""Rebuild the AIthon commits under another name and email. Everything else stays as it is: each commit's
files, message and dates. Only the author and committer change.

    python rename.py "Your Name" "you@company.com"                 # aithon.bundle beside this script -> ./aithon
    python rename.py "Your Name" "you@company.com" BUNDLE TARGET   # another bundle or target folder

Then, in TARGET: git remote add origin <internal repository URL> && git push -u origin main

It runs git about a dozen times in all, whatever the number of commits: the history goes out in one
`git fast-export` stream and comes back in one `git fast-import`, with only the name and email changed.
"""

import re
import subprocess
import sys
from pathlib import Path

BRANCH = b"refs/heads/aithon/main"
# An author or committer line of the stream: who, then the date and zone, kept as they are.
PERSON = re.compile(rb"^(author|committer) [^<]*<[^>]*> (\d+ [+-]\d{4})$")


def git(*args: str, cwd: Path, stdin: bytes = b"") -> bytes:
    done = subprocess.run(["git", *args], cwd=cwd, input=stdin, capture_output=True, check=False)
    if done.returncode != 0:
        sys.exit(f"git {args[0]} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def renamed(stream: bytes, person: bytes) -> bytes:
    """The fast-export stream, each author and committer replaced, the branch named main.

    A `data <n>` block (a commit message) is copied byte for byte, so a message line that looks
    like a command is never touched.
    """
    out = bytearray()
    pos = 0
    while pos < len(stream):
        end = stream.index(b"\n", pos) + 1
        line = stream[pos:end]
        pos = end
        if line.startswith(b"data "):
            size = int(line[5:-1])
            out += line + stream[pos : pos + size]
            pos += size
            continue
        match = PERSON.match(line[:-1])
        if match:
            line = match[1] + b" " + person + b" " + match[2] + b"\n"
        elif line.startswith((b"commit ", b"reset ")) and line[:-1].endswith(b" " + BRANCH):
            line = line[: -len(BRANCH) - 1] + b"refs/heads/main\n"
        out += line
    return bytes(out)


def main(argv: list) -> int:
    if len(argv) < 2:
        print("usage: python rename.py NAME EMAIL [BUNDLE] [TARGET]", file=sys.stderr)
        return 2
    name, email = argv[0], argv[1]
    bundle = Path(argv[2]) if len(argv) > 2 else Path(__file__).resolve().parent / "aithon.bundle"
    target = Path(argv[3] if len(argv) > 3 else "aithon").resolve()
    if target.exists():
        print(f"{target} already exists; give another TARGET", file=sys.stderr)
        return 2
    if "<" in name + email or ">" in name + email or "\n" in name + email:
        print("the name and email may not hold <, > or a line break", file=sys.stderr)
        return 2

    here = Path.cwd()
    identity = ("-c", f"user.name={name}", "-c", f"user.email={email}")
    git("clone", "-q", "--branch", "aithon/main", *identity, str(bundle.resolve()), str(target), cwd=here)
    git("remote", "remove", "origin", cwd=target)
    old_tip = git("rev-parse", "HEAD", cwd=target).decode().strip()

    # The files are in the repository already, so the stream carries only the commits (--no-data).
    stream = git("fast-export", "--no-data", "aithon/main", cwd=target)
    git("fast-import", "--quiet", cwd=target, stdin=renamed(stream, f"{name} <{email}>".encode()))
    git("checkout", "-q", "main", cwd=target)
    git("branch", "-q", "-D", "aithon/main", cwd=target)

    # Proof: every commit has the same files (tree), dates and message as before; only the name and email
    # changed.
    proof = ("log", "--format=%T %ad %cd%n%B", "--date=raw")
    if git(*proof, old_tip, cwd=target) != git(*proof, "HEAD", cwd=target):
        print("the rebuilt commits differ from the originals; nothing to push", file=sys.stderr)
        return 1
    git("reflog", "expire", "--expire=now", "--all", cwd=target)
    git("gc", "-q", "--prune=now", cwd=target)

    people = git("log", "--format=%an <%ae>|%cn <%ce>", cwd=target).decode().splitlines()
    print(f"done: {len(people)} commits on branch main in {target}, by:")
    for who in sorted({p for line in people for p in line.split("|")}):
        print(f"  {who}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
