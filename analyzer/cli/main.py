"""`analyzer`: the command line. Parses the arguments, runs one command, maps errors to exit codes."""

import argparse
from collections.abc import Sequence

from analyzer import __version__

EXIT_OK = 0
EXIT_FAILED = 1  # the operation itself failed
EXIT_USAGE = 2  # bad usage or a bad setting (argparse exits 2 too)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="analyzer",
        description="Writes ASPICE SWE.3 and SWE.4 documents from a C++ code base.",
    )
    parser.add_argument("--version", action="version", version=f"analyzer {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return EXIT_OK
