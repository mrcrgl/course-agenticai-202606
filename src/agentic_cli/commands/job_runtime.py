from __future__ import annotations

from argparse import ArgumentParser, Namespace

from ..env import load_dotenv
from ..job_models import JobRuntimeContext
from ..job_runtime import JobRuntime
from ..settings import load_settings
from .registry import Command


def configure_parser(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress startup output.",
    )


def handle(args: Namespace) -> int:
    load_dotenv()
    settings = load_settings()
    runtime = JobRuntime(
        state_dir=settings.state_dir,
        config_dir=settings.config_dir,
        context=JobRuntimeContext(
            config_dir=settings.config_dir,
            state_dir=settings.state_dir,
            api_base_url=settings.api_base_url,
            api_key=settings.api_key,
            model=settings.model,
            embedding_model=settings.embedding_model,
            qdrant_url=settings.qdrant_url,
            timeout_seconds=settings.timeout_seconds,
            skill_max_user_messages=settings.skill_max_user_messages,
        ),
    )
    if not args.quiet:
        print("job runtime started")
    return runtime.run_forever()


COMMAND = Command(
    name="job-runtime",
    help="Run the background job processor loop.",
    configure=configure_parser,
    handler=handle,
)
