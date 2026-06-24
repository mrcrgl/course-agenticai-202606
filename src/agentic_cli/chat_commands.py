from __future__ import annotations

from pathlib import Path

from .config_loader import list_agent_profiles
from .skill_models import ActiveSkillSummary, SkillSummary
from .tool_models import MCPServerStatus, ToolSummary
from .ui import render_box, render_dashboard, render_section


def format_chat_help() -> str:
    return render_dashboard(
        "Slash Commands",
        ["Keyboard-first controls for the chat session."],
        [
            (
                "Navigation",
                (
                    "/? show all commands",
                    "/agents list all agents",
                    "/agent {slug} select agent",
                    "/prompt print the rendered system prompt",
                ),
            ),
            (
                "Session",
                (
                    "/memory show memory statistics",
                    "/close derive closing memory and exit",
                ),
            ),
            (
                "Tools",
                (
                    "/tools list available tools",
                    "/mcp show MCP servers and status",
                ),
            ),
            (
                "Skills",
                (
                    "/skills list discovered skills",
                    "/skills active show active skills",
                    "/skill activate {name}",
                    "/skill offload {name}",
                ),
            ),
        ],
    )


def format_agent_list(config_dir: Path) -> str:
    agents = list_agent_profiles(config_dir)
    if not agents:
        return render_box("Agents", "No agents configured.")
    lines: list[str] = []
    for agent in agents:
        marker = " [default]" if agent.default else ""
        model = f" model={agent.model}" if agent.model else ""
        lines.append(f"- {agent.slug}{marker} ({agent.name}){model}")
    return render_section("Configured Agents", lines)


def format_rendered_prompt(prompt: str) -> str:
    return render_box("Rendered System Prompt", prompt)


def format_tool_list(tools: tuple[ToolSummary, ...]) -> str:
    if not tools:
        return render_box("Tools", "No tools defined.")
    lines = []
    for tool in tools:
        marker = "[x]" if tool.available else "[ ]"
        lines.append(f"{marker} {tool.name} - {tool.description}")
    return render_section("Tools", lines)


def format_mcp_servers(servers: tuple[MCPServerStatus, ...]) -> str:
    if not servers:
        return render_box("MCP Servers", "No MCP integrations configured.")
    lines: list[str] = []
    for server in servers:
        state = "reachable" if server.reachable else f"unreachable: {server.error or 'unknown error'}"
        lines.append(f"- {server.key} ({server.name}) {state} tools={server.tool_count} url={server.url}")
    return render_section("MCP Servers", lines)


def format_skill_list(skills: tuple[SkillSummary, ...]) -> str:
    if not skills:
        return render_box("Skills", "No skills discovered.")
    lines: list[str] = []
    for skill in skills:
        marker = "[x]" if skill.active else "[ ]"
        remaining = f" remaining={skill.user_messages_remaining}" if skill.user_messages_remaining is not None else ""
        lines.append(f"{marker} {skill.name} ({skill.scope}){remaining} - {skill.description}")
        lines.append(f"  {skill.location}")
    return render_section("Skills", lines)


def format_active_skill_list(skills: tuple[ActiveSkillSummary, ...]) -> str:
    if not skills:
        return render_box("Active Skills", "No skills are currently active.")
    lines: list[str] = []
    for skill in skills:
        lines.append(
            f"- {skill.name} ({skill.scope}) seen={skill.user_messages_seen} remaining={skill.user_messages_remaining}"
        )
        lines.append(f"  {skill.location}")
    return render_section("Active Skills", lines)
