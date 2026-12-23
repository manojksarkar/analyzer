"""`analyzer`: the command line. It parses the arguments, runs one command and maps errors to exit codes;
the work is done by the package.

Exit codes: 0 success, 1 the operation failed, 2 bad usage or a bad setting.
"""

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from analyzer import __version__
from analyzer.config import ConfigError, banner, load_config, read_env_file

EXIT_OK = 0
EXIT_FAILED = 1  # the operation itself failed
EXIT_USAGE = 2  # bad usage or a bad setting (argparse exits 2 too)

Handler = Callable[[argparse.Namespace, Mapping[str, str]], int]


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handler: Handler = args.handler
    try:
        return handler(args, environment(args.env_file))
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="analyzer",
        description="Writes ASPICE SWE.3 and SWE.4 documents from a C++ code base.",
    )
    parser.add_argument("--version", action="version", version=f"analyzer {__version__}")
    parser.add_argument(
        "--env-file", type=Path, help="server settings as KEY=VALUE lines; they win over the environment"
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    show = commands.add_parser("config", help="print the settings a run would use (secrets hidden)")
    show.add_argument("--config", type=Path, required=True, help="the project's config file (JSONC)")
    show.set_defaults(handler=_config_command)
    return parser


def environment(env_file: Path | None) -> dict[str, str]:
    """The process environment, with the env file's values on top."""
    env = dict(os.environ)
    if env_file is not None:
        if not env_file.is_file():
            raise ConfigError(None, f"no env file at {env_file}")
        env |= read_env_file(env_file)
    return env


def _config_command(args: argparse.Namespace, env: Mapping[str, str]) -> int:
    print(banner(load_config(args.config, env)))
    return EXIT_OK
