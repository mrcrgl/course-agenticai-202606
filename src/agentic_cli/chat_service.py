from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict

from .audit import next_turn_number, write_request_audit, write_response_audit
from .chat_commands import (
    format_active_skill_list,
    format_agent_list,
    format_chat_help,
    format_mcp_servers,
    format_rendered_prompt,
    format_skill_list,
    format_tool_list,
)
from .config_loader import load_agent_profile, load_base_system_prompt
from .config_models import AgentProfile, BaseSystemPrompt
from .memory_service import MemoryManager
from .prompt_builder import build_system_prompt
from .settings import AppSettings
from .skills_service import SkillService, SkillServiceError
from .tool_models import ToolCall
from .tool_port import ToolPort, ToolPortError
from .transport import ChatTransportError, stream_chat_completion_events
from .ui import BoxStream, render_box, render_dashboard, render_status_line, truncate_text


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
    if skill_service.discovery_warnings:
        print(
            render_box(
                "Skill Discovery Warnings", "\n".join(skill_service.discovery_warnings)
            )
        )
    if not session.model:
        print(
            "No model configured. Set AGENTIC_MODEL or the selected agent's model field."
        )
        return 1

    session.reset_conversation()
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
            if exit_code != 0:
                return exit_code
    except KeyboardInterrupt:
        session.close_gracefully(reason="Interrupted by Ctrl+C")
        return 0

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
        skills: SkillService,
        tools: ToolPort,
    ) -> None:
        self.settings = settings
        self.base_prompt = base_prompt
        self.agent = agent
        self.model = model
        self.turn = turn
        self.closed = False
        self.conversation: list[dict[str, str]] = []
        self.memory = memory
        self.skills = skills
        self.tools = tools

    def reset_conversation(self) -> None:
        system_prompt = self._render_system_prompt()
        self.conversation = [{"role": "system", "content": system_prompt}]

    def _sync_system_prompt(self, messages: list[dict[str, str]] | None = None) -> None:
        system_prompt = self._render_system_prompt()
        if self.conversation:
            self.conversation[0] = {"role": "system", "content": system_prompt}
        else:
            self.conversation = [{"role": "system", "content": system_prompt}]
        if messages:
            messages[0] = {"role": "system", "content": system_prompt}

    def _render_system_prompt(self) -> str:
        return build_system_prompt(
            self.base_prompt,
            self.agent,
            skills_section=self.skills.system_prompt_section(),
        )

    def show_banner(self) -> None:
        memory_names = ", ".join(strategy.slug for strategy in self.memory.strategies) or "none"
        tool_names = ", ".join(tool.name for tool in self.tools.list_tools(self.agent) if tool.available) or "none"
        active_skills = ", ".join(skill.name for skill in self.skills.active_skills()) or "none"
        print(
            render_dashboard(
                "Agentic Chat",
                [
                    f"agent: {self.agent.slug} ({self.agent.name})",
                    f"model: {self.model}",
                    f"turn: {self.turn}",
                    "interactive: yes",
                ],
                [
                    (
                        "Current Context",
                        (
                            f"memory strategies: {memory_names}",
                            f"active skills: {active_skills}",
                            f"enabled tools: {tool_names}",
                        ),
                    ),
                    (
                        "Shortcuts",
                        (
                            "/? /agents /agent /tools /skills /skill /prompt /memory /close",
                        ),
                    ),
                ],
            )
        )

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

        if command == "/tools":
            print(format_tool_list(self.tools.list_tools(self.agent)))
            return 0

        if command == "/skills":
            print(format_skill_list(self.skills.list_skills()))
            return 0

        if command == "/skills active":
            print(format_active_skill_list(self.skills.active_skills()))
            return 0

        if command.startswith("/skill "):
            return self._handle_skill_command(command)

        if command == "/mcp":
            print(format_mcp_servers(self.tools.list_mcp_servers()))
            return 0

        if command == "/prompt":
            print(format_rendered_prompt(self._render_system_prompt()))
            return 0

        if command == "/close":
            self.close_gracefully(reason="Thread closed")
            return 0

        if command.startswith("/agent "):
            slug = command[len("/agent ") :].strip()
            if not slug:
                print("Usage: /agent {slug}")
                return 1
            return self._select_agent(slug)

        print("Unknown slash command. Use /? to list commands.")
        return 1

    def close_gracefully(self, *, reason: str) -> None:
        if self.closed:
            return
        self.memory.derive(
            trigger="on_thread_close", turn=self.turn, transcript=self.conversation[1:]
        )
        self.closed = True
        print(render_status_line(f"session closed: {reason}"))

    def _handle_skill_command(self, command: str) -> int:
        parts = command.split(maxsplit=2)
        if len(parts) < 3:
            print("Usage: /skill activate {name} | /skill offload {name}")
            return 1
        _, action, skill_name = parts
        skill_name = skill_name.strip()
        if action == "activate":
            try:
                result = self.skills.activate(skill_name)
            except SkillServiceError as exc:
                print(f"Configuration error: {exc}")
                return 1
            self._sync_system_prompt()
            print(render_status_line(f"skill {result.name} activated..."))
            return 0
        if action == "offload":
            try:
                result = self.skills.offload(skill_name)
            except SkillServiceError as exc:
                print(f"Configuration error: {exc}")
                return 1
            self._sync_system_prompt()
            print(render_status_line(f"skill {result.name} offloaded..."))
            return 0
        print("Usage: /skill activate {name} | /skill offload {name}")
        return 1

    def _run_turn(self, user_message: str) -> int:
        user_entry = {"role": "user", "content": user_message}
        print(render_box("You", user_message))
        request_messages = self._build_request_messages(user_message, user_entry)
        self.conversation.append(user_entry)
        tool_trace: list[dict[str, str]] = []
        request_record = {
            "turn": self.turn,
            "kind": "request",
            "timestamp": int(time.time()),
            "agent": asdict(self.agent),
            "base_system_prompt": asdict(self.base_prompt),
            "model": self.model,
            "api_base_url": self.settings.api_base_url,
            "messages": request_messages,
            "tools": self.tools.openai_tool_specs(self.agent),
        }
        write_request_audit(self.settings.state_dir, self.turn, request_record)

        try:
            assistant_message, tool_trace = self._run_tool_enabled_response(
                request_messages
            )
        except (
            ChatTransportError,
            ToolPortError,
            ValueError,
            TypeError,
            json.JSONDecodeError,
        ) as exc:
            print(render_box("Transport Error", str(exc)))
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
                "tool_trace": tool_trace if "tool_trace" in locals() else [],
            }
            write_response_audit(self.settings.state_dir, self.turn, error_record)
            return 1

        assistant_text = assistant_message.get("content", "")
        self.memory.derive(
            trigger="on_llm_reply",
            turn=self.turn,
            transcript=self.conversation[1:],
        )
        auto_offloaded = self.skills.advance_user_message()
        if auto_offloaded:
            self._sync_system_prompt()
            for result in auto_offloaded:
                print(render_status_line(f"skill {result.name} auto-offloaded..."))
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
            "tool_trace": tool_trace,
            "auto_offloaded_skills": [asdict(result) for result in auto_offloaded],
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
            embedding_model=self.settings.embedding_model,
            api_base_url=self.settings.api_base_url,
            api_key=self.settings.api_key,
            qdrant_url=self.settings.qdrant_url,
            timeout_seconds=self.settings.timeout_seconds,
        )

    def _build_request_messages(
        self, user_message: str, user_entry: dict[str, str]
    ) -> list[dict[str, str]]:
        return (
            self.conversation[:1]
            + self.memory.injection_messages(user_message)
            + self.conversation[1:]
            + [user_entry]
        )

    def _run_tool_enabled_response(
        self, request_messages: list[dict[str, str]]
    ) -> tuple[dict[str, object], list[dict[str, str]]]:
        messages = list(request_messages)
        tool_trace: list[dict[str, str]] = []
        consecutive_tool_calls = 0
        available_tools = self.tools.openai_tool_specs(self.agent)

        while True:
            response_stream = BoxStream("Assistant")
            response_stream.start(subtitle=f"agent={self.agent.slug} turn={self.turn}")
            assistant_content_parts: list[str] = []
            tool_call_parts: dict[int, dict[str, object]] = {}
            try:
                for event in stream_chat_completion_events(
                    api_base_url=self.settings.api_base_url,
                    api_key=self.settings.api_key,
                    model=self.model,
                    messages=messages,
                    tools=available_tools,
                    timeout_seconds=self.settings.timeout_seconds,
                ):
                    for choice in event.get("choices") or []:
                        delta = choice.get("delta") or {}
                        content = delta.get("content")
                        if content:
                            text = str(content)
                            assistant_content_parts.append(text)
                            response_stream.write(text)
                        raw_tool_calls = delta.get("tool_calls") or []
                        if isinstance(raw_tool_calls, list):
                            for raw_call in raw_tool_calls:
                                if not isinstance(raw_call, dict):
                                    continue
                                index = int(raw_call.get("index", len(tool_call_parts)))
                                entry = tool_call_parts.setdefault(
                                    index,
                                    {"id": "", "name": "", "arguments_parts": []},
                                )
                                call_id = raw_call.get("id")
                                if call_id:
                                    entry["id"] = str(call_id)
                                function = raw_call.get("function") or {}
                                if isinstance(function, dict):
                                    name = function.get("name")
                                    if name:
                                        entry["name"] = str(name)
                                    arguments = function.get("arguments")
                                    if arguments:
                                        parts = entry.setdefault("arguments_parts", [])
                                        if isinstance(parts, list):
                                            parts.append(str(arguments))
            finally:
                response_stream.finish()

            assistant_content = "".join(assistant_content_parts)
            tool_calls = [
                ToolCall(
                    id=str(entry.get("id", "")),
                    name=str(entry.get("name", "")).strip(),
                    arguments=_parse_tool_arguments(entry.get("arguments_parts", [])),
                )
                for _, entry in sorted(tool_call_parts.items())
            ]
            assistant_message: dict[str, object] = {
                "role": "assistant",
                "content": assistant_content,
            }
            if tool_calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.arguments),
                        },
                    }
                    for call in tool_calls
                ]

            messages.append(assistant_message)
            self.conversation.append(assistant_message)

            if not tool_calls:
                return assistant_message, tool_trace

            for call in tool_calls:
                consecutive_tool_calls += 1
                if consecutive_tool_calls > 32:
                    raise ValueError(
                        "tool call limit exceeded (32 consecutive tool calls)"
                    )
                result = self.tools.execute(self.agent, call.name, call.arguments)
                tool_trace.append(
                    {
                        "tool_call_id": call.id,
                        "name": call.name,
                        "arguments": json.dumps(call.arguments),
                        "content": result.content,
                    }
                )
                print(render_status_line(f"calling tool {call.name}..."))
                if result.metadata.get("status") in {
                    "activated",
                    "already_active",
                    "offloaded",
                }:
                    self._sync_system_prompt(messages)
                tool_message = {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result.content,
                }
                messages.append(tool_message)
                self.conversation.append(tool_message)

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
            print(
                "No model configured. Set AGENTIC_MODEL or the selected agent's model field."
            )
            return 1

        try:
            self.memory = self._build_memory_manager()
        except (FileNotFoundError, ValueError, KeyError) as exc:
            print(f"Configuration error: {exc}")
            return 1
        self.reset_conversation()
        print(f"Selected agent: {self.agent.slug}")
        return 0


def _parse_tool_arguments(parts: object) -> dict[str, object]:
    if not isinstance(parts, list):
        return {}
    text = "".join(str(part) for part in parts).strip()
    if not text:
        return {}
    parsed = json.loads(text)
    return parsed if isinstance(parsed, dict) else {}
