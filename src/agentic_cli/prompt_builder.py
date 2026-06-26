from __future__ import annotations

from .config_models import AgentProfile, BaseSystemPrompt


def build_system_prompt(base_prompt: BaseSystemPrompt, agent: AgentProfile, *, skills_section: str = "") -> str:
    lines: list[str] = [
        "Purpose:",
        base_prompt.purpose,
        "",
        "Base instructions:",
    ]
    lines.extend(f"- {instruction}" for instruction in base_prompt.instructions)
    lines.extend(
        [
            "",
            f"Active agent: {agent.slug} ({agent.name})",
            f"Role: {agent.role}",
            "",
            "Boundaries:",
        ]
    )
    lines.extend(f"- {boundary}" for boundary in agent.boundaries)
    lines.extend(
        [
            "",
            "Do's:",
        ]
    )
    lines.extend(f"- {item}" for item in agent.dos)
    lines.extend(
        [
            "",
            "Don'ts:",
        ]
    )
    lines.extend(f"- {item}" for item in agent.donts)
    lines.extend(
        [
            "",
            "Behaviour:",
        ]
    )
    lines.extend(f"- {item}" for item in agent.behaviour)
    lines.extend(
        [
            "",
            "Operating rule:",
            "- Do not rely on public knowledge. Work from the provided repository context and user instructions only.",
            "- Enabled tools are part of the active agent's capabilities. If the user asks to inspect, create, or modify files in the local project, or execute code, use run_container_shell instead of refusing or guessing. Refuse only when the requested path is outside the filesystem whitelist or the request violates guardrails.",
        ]
    )
    if skills_section.strip():
        lines.extend(["", skills_section.strip()])
    return "\n".join(lines)
