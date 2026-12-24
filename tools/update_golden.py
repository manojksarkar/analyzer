"""Rewrite the expected-output files of tests/golden/ from the current code:

    python -m tools.update_golden

Run it only when a change to the output is intended, and commit the files' diff with the change that
moved them, saying why."""

from collections.abc import Callable
from typing import Any

from analyzer.snapshot import to_json
from tests.sample_run import GOLDEN, sample_snapshot

FILES: dict[str, Callable[[], Any]] = {"sample.json": sample_snapshot}


def main() -> None:
    GOLDEN.mkdir(exist_ok=True)
    for name, make in FILES.items():
        path = GOLDEN / name
        path.write_text(to_json(make()), encoding="utf-8", newline="\n")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
