from __future__ import annotations

from argparse import ArgumentParser, Namespace

from ..env import load_dotenv
from ..scorecard_dashboard import serve_scorecard_dashboard
from ..settings import load_settings
from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument("--host", default="127.0.0.1", help="Dashboard bind host.")
    parser.add_argument("--port", type=int, default=8765, help="Dashboard bind port.")


def handle(args: Namespace) -> int:
    load_dotenv()
    settings = load_settings()
    serve_scorecard_dashboard(
        state_dir=settings.state_dir,
        host=args.host,
        port=args.port,
    )
    return 0


COMMAND = Command(
    name="scorecards",
    help="Serve the scorecard dashboard.",
    configure=configure_parser,
    handler=handle,
)
