from __future__ import annotations

from argparse import ArgumentParser, Namespace

from ..embedding_math import cosine_similarity
from ..embedding_service import fetch_embedding
from ..settings import load_settings
from ..transport import ChatTransportError
from ..ui import render_box, render_key_values
from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument("left", help="First string to compare.")
    parser.add_argument("right", help="Second string to compare.")
    parser.add_argument("--model", help="Override the embedding model.")


def handle(args: Namespace) -> int:
    settings = load_settings(model_override=args.model)
    model = settings.embedding_model
    if not model:
        print("No embedding model configured. Set AGENTIC_EMBEDDING_MODEL or AGENTIC_MODEL, or pass --model.")
        return 1

    try:
        left_embedding = fetch_embedding(
            api_base_url=settings.api_base_url,
            api_key=settings.api_key,
            model=model,
            text=args.left,
            timeout_seconds=settings.timeout_seconds,
        )
        right_embedding = fetch_embedding(
            api_base_url=settings.api_base_url,
            api_key=settings.api_key,
            model=model,
            text=args.right,
            timeout_seconds=settings.timeout_seconds,
        )
        similarity = cosine_similarity(left_embedding, right_embedding)
    except (ChatTransportError, ValueError) as exc:
        print(render_box("Embedding Compare Error", str(exc)))
        return 1

    print(
        render_key_values(
            "Embedding Compare",
            [
                ("model", model),
                ("left_dimensions", str(len(left_embedding))),
                ("right_dimensions", str(len(right_embedding))),
                ("cosine_similarity", f"{similarity:.6f}"),
            ],
        )
    )
    return 0


COMMAND = Command(
    name="compare",
    help="Compare two strings using embeddings.",
    configure=configure_parser,
    handler=handle,
)
