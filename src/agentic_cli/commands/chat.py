from __future__ import annotations

from argparse import ArgumentParser, Namespace

from ..chat_service import run_chat_session
from ..env import load_dotenv
from ..settings import load_settings
from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument("message", nargs="?", help="User message to send. If omitted, enter interactive mode.")
    parser.add_argument("--agent", dest="agent", help="Override the active agent slug.")
    parser.add_argument("--model", dest="model", help="Override the active model name.")


def handle(args: Namespace) -> int:
    load_dotenv()
    settings = load_settings(agent_override=args.agent, model_override=args.model)
    return run_chat_session(settings, message=args.message)


COMMAND = Command(
    name="chat",
    help="Start the streaming chat loop.",
    configure=configure_parser,
    handler=handle,
)
