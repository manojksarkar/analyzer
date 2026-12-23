"""Copy the latest stage's files into the repository folder.

Run it in the analyzer folder, after `git fetch origin`:

    python copy_stage.py origin/aithon/build ..\\aithon            # copy; list what only the target has
    python copy_stage.py origin/aithon/build ..\\aithon --delete   # the same, and delete those files

SOURCE is a branch of this git repository, or a folder. Every file and folder is copied except `.git`,
this script, and what is never committed: virtual environments, installed packages, caches, run output
and secrets (`.env`). Nothing is committed: review the change with `git status` in the target, then
commit it yourself.
"""

import argparse
import filecmp
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

SKIP_NAMES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".coverage",
    "htmlcov",
    "out",
    "cache",
    ".idea",
    ".vscode",
    ".DS_Store",
    "Thumbs.db",
}
SKIP_SUFFIXES = {".pyc", ".pyo"}
SCRIPT = Path(__file__).resolve()


def skipped(path: Path) -> bool:
    if path.resolve() == SCRIPT:
        return True
    name = path.name
    if name in SKIP_NAMES or path.suffix in SKIP_SUFFIXES:
        return True
    return name.startswith(".env") and name != ".env.example"


def files_under(root: Path) -> set[Path]:
    """Every file under `root` that is copied, relative to `root`."""
    found: set[Path] = set()
    pending = [root]
    while pending:
        folder = pending.pop()
        for entry in folder.iterdir():
            if skipped(entry):
                continue
            if entry.is_dir():
                pending.append(entry)
            else:
                found.add(entry.relative_to(root))
    return found


def git(*args: str) -> bytes | None:
    try:
        result = subprocess.run(["git", "-c", "core.autocrlf=false", *args], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout


def export_branch(ref: str, into: Path) -> None:
    """The files of `ref` in this repository, written into `into`."""
    data = git("archive", "--format=tar", ref)
    if data is None:
        raise RuntimeError(f"cannot read {ref}: run `git fetch origin` in the analyzer folder first")
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(into, filter="data")


def copy(source: Path, target: Path, delete: bool) -> None:
    wanted = files_under(source)
    present = files_under(target)
    created = sorted(wanted - present)
    changed = sorted(p for p in wanted & present if not filecmp.cmp(source / p, target / p, shallow=False))
    extra = sorted(present - wanted)

    for relative in created + changed:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, destination)

    if delete:
        for relative in extra:
            (target / relative).unlink()
        for folder in sorted({target / p.parent for p in extra}, key=lambda f: len(f.parts), reverse=True):
            while folder != target and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent

    unchanged = len(wanted) - len(created) - len(changed)
    print(f"created: {len(created)}, changed: {len(changed)}, unchanged: {unchanged}")
    for relative in created:
        print(f"  + {relative.as_posix()}")
    for relative in changed:
        print(f"  ~ {relative.as_posix()}")
    if extra:
        verb = "deleted" if delete else "only in the target (run with --delete to remove)"
        print(f"{verb}: {len(extra)}")
        for relative in extra:
            print(f"  - {relative.as_posix()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy the latest stage's files into the repository folder.")
    parser.add_argument("source", help="a branch of this repository (origin/aithon/build), or a folder")
    parser.add_argument("target", type=Path, help="the repository folder")
    parser.add_argument("--delete", action="store_true", help="delete files the source no longer has")
    args = parser.parse_args()
    target = args.target.resolve()
    if not target.is_dir():
        print(f"error: no target folder at {target}", file=sys.stderr)
        return 2

    folder = Path(args.source)
    if folder.is_dir():
        source = folder.resolve()
        if source == target or source in target.parents or target in source.parents:
            print("error: the source and target folders must be apart", file=sys.stderr)
            return 2
        subject = git("-C", str(source), "log", "-1", "--format=%h %s")
        if subject:
            print(f"source at: {subject.decode().strip()}")
        copy(source, target, args.delete)
        return 0

    subject = git("log", "-1", "--format=%h %s", args.source)
    if subject is None:
        print(
            f"error: {args.source} is neither a folder nor a branch here; run `git fetch origin`",
            file=sys.stderr,
        )
        return 2
    print(f"source at: {subject.decode().strip()}")
    with tempfile.TemporaryDirectory() as temp:
        try:
            export_branch(args.source, Path(temp))
        except RuntimeError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        copy(Path(temp), target, args.delete)
    return 0


if __name__ == "__main__":
    sys.exit(main())
