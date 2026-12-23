"""Copy one stage's files from a source folder into the repository folder.

    python copy_stage.py SOURCE TARGET            # copy, and list what TARGET has that SOURCE has not
    python copy_stage.py SOURCE TARGET --delete   # the same, and delete those files from TARGET

Every file and folder is copied except `.git`, this script, and what is never committed: virtual
environments, installed packages, caches, run output and secrets (`.env`). Nothing is committed: review
the change with `git status` in TARGET, then commit it yourself.
"""

import argparse
import filecmp
import shutil
import subprocess
import sys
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


def source_commit(source: Path) -> str | None:
    """The commit the source folder is at, when it is a git checkout: `<id> <subject>`."""
    try:
        result = subprocess.run(
            ["git", "-C", str(source), "log", "-1", "--format=%h %s"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy one stage's files into the repository folder.")
    parser.add_argument("source", type=Path, help="the folder with the stage's files")
    parser.add_argument("target", type=Path, help="the repository folder")
    parser.add_argument("--delete", action="store_true", help="delete files the source no longer has")
    args = parser.parse_args()
    source, target = args.source.resolve(), args.target.resolve()

    if not source.is_dir():
        print(f"error: no source folder at {source}", file=sys.stderr)
        return 2
    if not target.is_dir():
        print(f"error: no target folder at {target}", file=sys.stderr)
        return 2
    if source == target or source in target.parents or target in source.parents:
        print("error: the source and target folders must be apart", file=sys.stderr)
        return 2

    wanted = files_under(source)
    present = files_under(target)
    created = sorted(wanted - present)
    changed = sorted(p for p in wanted & present if not filecmp.cmp(source / p, target / p, shallow=False))
    extra = sorted(present - wanted)

    for relative in created + changed:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, destination)

    if args.delete:
        for relative in extra:
            (target / relative).unlink()
        for folder in sorted({target / p.parent for p in extra}, key=lambda f: len(f.parts), reverse=True):
            while folder != target and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent

    commit = source_commit(source)
    if commit:
        print(f"source at: {commit}")
    unchanged = len(wanted) - len(created) - len(changed)
    print(f"created: {len(created)}, changed: {len(changed)}, unchanged: {unchanged}")
    for relative in created:
        print(f"  + {relative.as_posix()}")
    for relative in changed:
        print(f"  ~ {relative.as_posix()}")
    if extra:
        verb = "deleted" if args.delete else "only in the target (run with --delete to remove)"
        print(f"{verb}: {len(extra)}")
        for relative in extra:
            print(f"  - {relative.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
