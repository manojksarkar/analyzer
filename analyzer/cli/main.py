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
from analyzer.derive import derive
from analyzer.parse import ParseError, parse_project
from analyzer.parse.layout import component_groups
from analyzer.snapshot import snapshot, to_json

EXIT_OK = 0
EXIT_FAILED = 1  # the operation itself failed
EXIT_USAGE = 2  # bad usage or a bad setting (argparse exits 2 too)

Handler = Callable[[argparse.Namespace, Mapping[str, str]], int]


class UsageError(Exception):
    """A path given on the command line is not there."""


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handler: Handler = args.handler
    try:
        return handler(args, environment(args.env_file))
    except (ConfigError, UsageError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except ParseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_FAILED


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
    model = commands.add_parser("model", help="parse and derive, and write the model as JSON")
    model.add_argument("--source", type=Path, required=True, help="the root of the C++ code")
    model.add_argument("--config", type=Path, required=True, help="the project's config file (JSONC)")
    model.add_argument("--out", type=Path, required=True, help="the JSON file to write")
    model.set_defaults(handler=_model_command)
    return parser


def environment(env_file: Path | None) -> dict[str, str]:
    """The process environment, with the env file's values on top."""
    env = dict(os.environ)
    if env_file is not None:
        if not env_file.is_file():
            raise UsageError(f"no env file at {env_file}")
        env |= read_env_file(env_file)
    return env


def _config_command(args: argparse.Namespace, env: Mapping[str, str]) -> int:
    print(banner(load_config(args.config, env)))
    return EXIT_OK


def _model_command(args: argparse.Namespace, env: Mapping[str, str]) -> int:
    config = load_config(args.config, env)
    if not args.source.is_dir():
        raise UsageError(f"no source folder at {args.source}")
    model = parse_project(args.source, config.document, config.server.toolchain)
    derived = derive(model, component_groups(config.document))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(to_json(snapshot(model, derived)), encoding="utf-8", newline="\n")
    published = sum(info.published for info in derived.functions.values())
    print(
        f"parsed: {len(model.functions)} functions ({published} published), {len(model.globals)} globals, "
        f"{len(model.diagnostics)} errors in the code -> {args.out}"
    )
    return EXIT_OK
