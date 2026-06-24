from __future__ import annotations

import sys
from argparse import ArgumentParser, Namespace

from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Print only the exit status.",
    )


def handle(args: Namespace) -> int:
    ok = sys.version_info >= (3, 10)
    if not args.quiet:
        status = "ok" if ok else "unsupported"
        print(f"Python {sys.version.split()[0]}: {status}")
    return 0 if ok else 1


COMMAND = Command(
    name="doctor",
    help="Check the local Python runtime.",
    configure=configure_parser,
    handler=handle,
)
