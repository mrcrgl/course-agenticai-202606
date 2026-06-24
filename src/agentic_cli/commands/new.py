from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path
from textwrap import dedent

from .registry import Command

FUNCTIONS_DIR = Path(__file__).resolve().parents[1] / "functions"


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument(
        "name",
        help="Name of the new function module to create.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing module.",
    )


def _normalize_module_name(raw_name: str) -> str:
    module_name = raw_name.strip().replace("-", "_")
    if not module_name:
        raise ValueError("function name cannot be empty")
    if not module_name.replace("_", "").isalnum():
        raise ValueError("function name must contain only letters, numbers, dashes, or underscores")
    return module_name


def _render_function_stub(module_name: str) -> str:
    return dedent(
        f'''\
        """Function module for {module_name}."""

        from __future__ import annotations


        def run() -> int:
            """Execute the {module_name} function."""
            return 0
        '''
    )


def handle(args: Namespace) -> int:
    module_name = _normalize_module_name(args.name)
    FUNCTIONS_DIR.mkdir(parents=True, exist_ok=True)

    target_file = FUNCTIONS_DIR / f"{module_name}.py"
    if target_file.exists() and not args.force:
        print(f"{target_file} already exists. Use --force to overwrite.")
        return 1

    if not (FUNCTIONS_DIR / "__init__.py").exists():
        (FUNCTIONS_DIR / "__init__.py").write_text('"""Reusable agent functions."""\n', encoding="utf-8")

    target_file.write_text(_render_function_stub(module_name), encoding="utf-8")
    print(f"Created {target_file}")
    return 0


COMMAND = Command(
    name="new",
    help="Create a new function module scaffold.",
    configure=configure_parser,
    handler=handle,
)
