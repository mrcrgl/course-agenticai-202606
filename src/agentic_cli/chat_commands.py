from __future__ import annotations

from pathlib import Path

from .config_loader import list_agent_profiles


CHAT_COMMAND_HELP = (
    "/? show all commands",
    "/agents list all agents",
    "/agent {slug} select agent",
    "/prompt print the rendered system prompt",
    "/memory show memory statistics",
    "/close derive closing memory and exit",
)


def format_chat_help() -> str:
    return "Slash commands:\n" + "\n".join(CHAT_COMMAND_HELP)


def format_agent_list(config_dir: Path) -> str:
    agents = list_agent_profiles(config_dir)
    if not agents:
        return "No agents configured."
    lines: list[str] = ["Configured agents:"]
    for agent in agents:
        marker = " [default]" if agent.default else ""
        model = f" model={agent.model}" if agent.model else ""
        lines.append(f"- {agent.slug}{marker} ({agent.name}){model}")
    return "\n".join(lines)


def format_rendered_prompt(prompt: str) -> str:
    return "Rendered system prompt:\n" + prompt
