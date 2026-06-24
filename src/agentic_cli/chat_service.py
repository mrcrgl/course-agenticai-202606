from __future__ import annotations

import sys
import time
from dataclasses import asdict

from .audit import next_turn_number, write_request_audit, write_response_audit
from .chat_commands import format_agent_list, format_chat_help, format_rendered_prompt
from .config_loader import load_agent_profile, load_base_system_prompt
from .config_models import AgentProfile, BaseSystemPrompt
from .memory_service import MemoryManager
from .prompt_builder import build_system_prompt
from .settings import AppSettings
from .transport import ChatTransportError, stream_chat_completion


def run_chat_session(settings: AppSettings, *, message: str | None) -> int:
    settings.config_dir.mkdir(parents=True, exist_ok=True)
    settings.state_dir.mkdir(parents=True, exist_ok=True)

    try:
        base_prompt = load_base_system_prompt(settings.config_dir)
        agent = load_agent_profile(settings.config_dir, settings.agent_slug or None)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"Configuration error: {exc}")
        return 1

    try:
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
                api_base_url=settings.api_base_url,
                api_key=settings.api_key,
                timeout_seconds=settings.timeout_seconds,
            ),
        )
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"Configuration error: {exc}")
        return 1
    if not session.model:
        print("No model configured. Set AGENTIC_MODEL or the selected agent's model field.")
        return 1

    session.reset_conversation()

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
        if exit_code != 0:
            return exit_code

    return 0


class ChatSession:
    def __init__(
        self,
        *,
        settings: AppSettings,
        base_prompt: BaseSystemPrompt,
        agent: AgentProfile,
        model: str,
        turn: int,
        memory: MemoryManager,
    ) -> None:
        self.settings = settings
        self.base_prompt = base_prompt
        self.agent = agent
        self.model = model
        self.turn = turn
        self.closed = False
        self.conversation: list[dict[str, str]] = []
        self.memory = memory

    def reset_conversation(self) -> None:
        system_prompt = build_system_prompt(self.base_prompt, self.agent)
        self.conversation = [{"role": "system", "content": system_prompt}]

    def handle_message(self, user_message: str) -> int:
        if user_message.startswith("/"):
            return self._handle_slash_command(user_message)
        return self._run_turn(user_message)

    def _handle_slash_command(self, command: str) -> int:
        if command == "/?":
            print(format_chat_help())
            return 0

        if command == "/agents":
            print(format_agent_list(self.settings.config_dir))
            return 0

        if command == "/memory":
            print(self.memory.stats_text())
            return 0

        if command == "/prompt":
            print(format_rendered_prompt(build_system_prompt(self.base_prompt, self.agent)))
            return 0

        if command == "/close":
            self.memory.derive(trigger="on_thread_close", turn=self.turn, transcript=self.conversation[1:])
            self.closed = True
            print("Thread closed.")
            return 0

        if command.startswith("/agent "):
            slug = command[len("/agent ") :].strip()
            if not slug:
                print("Usage: /agent {slug}")
                return 1
            return self._select_agent(slug)

        print("Unknown slash command. Use /? to list commands.")
        return 1

    def _run_turn(self, user_message: str) -> int:
        user_entry = {"role": "user", "content": user_message}
        request_messages = self._build_request_messages(user_entry)
        request_record = {
            "turn": self.turn,
            "kind": "request",
            "timestamp": int(time.time()),
            "agent": asdict(self.agent),
            "base_system_prompt": asdict(self.base_prompt),
            "model": self.model,
            "api_base_url": self.settings.api_base_url,
            "messages": request_messages,
        }
        write_request_audit(self.settings.state_dir, self.turn, request_record)

        response_chunks: list[str] = []
        try:
            for chunk in stream_chat_completion(
                api_base_url=self.settings.api_base_url,
                api_key=self.settings.api_key,
                model=self.model,
                messages=request_messages,
                timeout_seconds=self.settings.timeout_seconds,
            ):
                response_chunks.append(chunk)
                print(chunk, end="", flush=True)
            print()
        except ChatTransportError as exc:
            print(f"\n{exc}")
            error_record = {
                "turn": self.turn,
                "kind": "response",
                "status": "error",
                "timestamp": int(time.time()),
                "agent": asdict(self.agent),
                "base_system_prompt": asdict(self.base_prompt),
                "model": self.model,
                "api_base_url": self.settings.api_base_url,
                "error": str(exc),
                "assistant_message": "",
            }
            write_response_audit(self.settings.state_dir, self.turn, error_record)
            return 1

        assistant_text = "".join(response_chunks)
        self.conversation.extend([user_entry, {"role": "assistant", "content": assistant_text}])
        self.memory.derive(
            trigger="on_llm_reply",
            turn=self.turn,
            transcript=self.conversation[1:],
        )
        response_record = {
            "turn": self.turn,
            "kind": "response",
            "status": "ok",
            "timestamp": int(time.time()),
            "agent": asdict(self.agent),
            "base_system_prompt": asdict(self.base_prompt),
            "model": self.model,
            "api_base_url": self.settings.api_base_url,
            "assistant_message": assistant_text,
        }
        write_response_audit(self.settings.state_dir, self.turn, response_record)
        self.turn += 1
        return 0

    def _build_memory_manager(self) -> MemoryManager:
        return MemoryManager(
            config_dir=self.settings.config_dir,
            state_dir=self.settings.state_dir,
            agent=self.agent,
            base_prompt=self.base_prompt,
            model=self.model,
            api_base_url=self.settings.api_base_url,
            api_key=self.settings.api_key,
            timeout_seconds=self.settings.timeout_seconds,
        )

    def _build_request_messages(self, user_entry: dict[str, str]) -> list[dict[str, str]]:
        return self.conversation[:1] + self.memory.injection_messages() + self.conversation[1:] + [user_entry]

    def _select_agent(self, slug: str) -> int:
        try:
            self.agent = load_agent_profile(self.settings.config_dir, slug)
        except (FileNotFoundError, ValueError, KeyError) as exc:
            print(f"Configuration error: {exc}")
            return 1

        if self.settings.model:
            self.model = self.settings.model
        elif self.agent.model:
            self.model = self.agent.model
        if not self.model:
            print("No model configured. Set AGENTIC_MODEL or the selected agent's model field.")
            return 1

        try:
            self.memory = self._build_memory_manager()
        except (FileNotFoundError, ValueError, KeyError) as exc:
            print(f"Configuration error: {exc}")
            return 1
        self.reset_conversation()
        print(f"Selected agent: {self.agent.slug}")
        return 0
