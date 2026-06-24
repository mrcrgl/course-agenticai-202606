from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path

from ..env import load_dotenv
from ..mcp_servers.documents import build_documents_server
from ..settings import load_settings
from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    subparsers = parser.add_subparsers(dest="mcp_server_command", metavar="subcommand", required=True)

    documents = subparsers.add_parser("documents", help="Run the documents MCP server.")
    documents.add_argument("--host", default="127.0.0.1", help="Host interface to bind to.")
    documents.add_argument("--port", type=int, default=8001, help="Port to bind to.")
    documents.add_argument("--path", default="/mcp", help="HTTP path for the streamable MCP endpoint.")
    documents.add_argument(
        "--state-dir",
        type=Path,
        help="Override the runtime state directory. Defaults to AGENTIC_STATE_DIR or ./state.",
    )
def _handle_mcp_server(args: Namespace) -> int:
    subcommand = getattr(args, "mcp_server_command", "")
    if subcommand != "documents":
        print(f"Unknown mcp-server subcommand: {subcommand}")
        return 1

    load_dotenv()
    settings = load_settings()
    state_dir = Path(args.state_dir or settings.state_dir)
    server = build_documents_server(
        state_dir=state_dir,
        host=str(args.host).strip(),
        port=int(args.port),
        streamable_http_path=str(args.path).strip(),
    )
    print(
        f"Starting documents MCP server on http://{args.host}:{args.port}"
        f"{args.path if str(args.path).startswith('/') else '/' + str(args.path).strip()}"
        f" using state dir {state_dir}"
    )
    server.run(transport="streamable-http")
    return 0


COMMAND = Command(
    name="mcp-server",
    help="Run a local MCP server.",
    configure=configure_parser,
    handler=_handle_mcp_server,
)
