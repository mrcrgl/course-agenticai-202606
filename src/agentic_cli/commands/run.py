from __future__ import annotations

import importlib
from argparse import ArgumentParser, Namespace

from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument(
        "name",
        help="Name of the function module to run.",
    )


def handle(args: Namespace) -> int:
    module_name = args.name.strip().replace("-", "_")
    module_path = f"agentic_cli.functions.{module_name}"

    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError as exc:
        if exc.name != module_path:
            raise
        print(f"Unknown function module: {module_name}")
        return 1

    run = getattr(module, "run", None)
    if run is None:
        print(f"{module_path} does not define a run() function")
        return 1

    result = run()
    return int(result or 0)


COMMAND = Command(
    name="run",
    help="Run a function module.",
    configure=configure_parser,
    handler=handle,
)
