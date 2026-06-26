from __future__ import annotations

import sys
import signal

from .audit import next_turn_number
from .chat_session import ChatSession
from .config_loader import load_agent_profile, load_base_system_prompt
from .guardrail_service import GUARDRAIL_REJECTED_EXIT_CODE, GuardrailService
from .memory_service import MemoryManager
from .scorecard_service import ScorecardService
from .settings import AppSettings
from .skills_service import SkillService
from .tool_port import ToolPort
from .ui import render_box


def run_chat_session(settings: AppSettings, *, message: str | None) -> int:
    settings.config_dir.mkdir(parents=True, exist_ok=True)
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    session: ChatSession | None = None

    def _handle_sigint(_: int, __: object) -> None:
        if session is not None:
            session.close_gracefully(reason="Interrupted by Ctrl+C")
        raise KeyboardInterrupt

    previous_sigint_handler = signal.signal(signal.SIGINT, _handle_sigint)

    try:
        base_prompt = load_base_system_prompt(settings.config_dir)
        agent = load_agent_profile(settings.config_dir, settings.agent_slug or None)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"Configuration error: {exc}")
        return 1

    try:
        skill_service = SkillService.discover(
            project_root=settings.config_dir.parent,
            max_user_messages=settings.skill_max_user_messages,
        )
        session = ChatSession(
            settings=settings,
            base_prompt=base_prompt,
            agent=agent,
            model=settings.model or agent.model,
            turn=next_turn_number(settings.state_dir),
            memory=MemoryManager(
                config_dir=settings.config_dir,
                state_dir=settings.state_dir,
                agent=agent,
                base_prompt=base_prompt,
                model=settings.model or agent.model,
                embedding_model=settings.embedding_model,
                api_base_url=settings.api_base_url,
                api_key=settings.api_key,
                qdrant_url=settings.qdrant_url,
                timeout_seconds=settings.timeout_seconds,
            ),
            guardrails=GuardrailService(
                config_dir=settings.config_dir,
                agent=agent,
            ),
            scorecards=ScorecardService(
                settings=settings,
                agent=agent,
                model=settings.model or agent.model,
            ),
            skills=skill_service,
            tools=ToolPort(
                config_dir=settings.config_dir,
                state_dir=settings.state_dir,
                timeout_seconds=settings.timeout_seconds,
                skill_service=skill_service,
            ),
        )
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"Configuration error: {exc}")
        return 1

    if not session.model:
        print(
            "No model configured. Set AGENTIC_MODEL or the selected agent's model field."
        )
        return 1

    interactive = message is None and sys.stdin.isatty()
    if interactive and skill_service.discovery_warnings:
        print(
            render_box(
                "Skill Discovery Warnings", "\n".join(skill_service.discovery_warnings)
            )
        )

    session.reset_conversation()
    if interactive:
        session.show_banner()

    try:
        if message is not None:
            return session.handle_message(message)

        if not sys.stdin.isatty():
            stdin_message = sys.stdin.read().strip()
            if stdin_message:
                return session.handle_message(stdin_message)
            print("No message provided.")
            return 1

        while True:
            try:
                user_message = input("you> ").strip()
            except EOFError:
                break
            if not user_message:
                continue
            if user_message.lower() in {"exit", "quit"}:
                break
            exit_code = session.handle_message(user_message)
            if session.closed:
                break
            if exit_code == GUARDRAIL_REJECTED_EXIT_CODE:
                continue
            if exit_code != 0:
                return exit_code
    except KeyboardInterrupt:
        if session is not None:
            session.close_gracefully(reason="Interrupted by Ctrl+C")
        return 0
    finally:
        signal.signal(signal.SIGINT, previous_sigint_handler)

    return 0
