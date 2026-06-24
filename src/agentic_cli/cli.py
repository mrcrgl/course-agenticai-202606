from __future__ import annotations

import argparse
from collections.abc import Sequence

from . import __version__
from .commands import COMMANDS
from .env import load_dotenv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentic-cli",
        description="CLI for the agentic system.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        metavar="command",
        required=True,
    )

    for command in COMMANDS:
        command.register(subparsers)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.error("no command handler configured")
    return handler(args)
