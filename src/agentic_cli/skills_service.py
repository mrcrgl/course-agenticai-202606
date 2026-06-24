from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .skill_models import ActiveSkillSummary, SkillActionResult, SkillDefinition, SkillSummary


@dataclass(slots=True)
class _ActiveSkill:
    definition: SkillDefinition
    user_messages_seen: int = 0


class SkillServiceError(RuntimeError):
    pass


class SkillService:
    def __init__(self, *, project_root: Path, max_user_messages: int) -> None:
        self.project_root = project_root
        self.max_user_messages = max_user_messages
        self._catalog = self._discover_catalog()
        self._active: dict[str, _ActiveSkill] = {}
        self.discovery_warnings: tuple[str, ...] = tuple(self._warnings)

    @classmethod
    def discover(cls, *, project_root: Path, max_user_messages: int) -> SkillService:
        return cls(project_root=project_root, max_user_messages=max_user_messages)

    @property
    def catalog(self) -> tuple[SkillDefinition, ...]:
        return tuple(self._catalog.values())

    def list_skills(self) -> tuple[SkillSummary, ...]:
        summaries: list[SkillSummary] = []
        for skill in self.catalog:
            active = self._active.get(skill.name)
            summaries.append(
                SkillSummary(
                    name=skill.name,
                    description=skill.description,
                    scope=skill.scope,
                    location=str(skill.location),
                    active=active is not None,
                    user_messages_remaining=self._remaining_messages(active),
                )
            )
        return tuple(summaries)

    def active_skills(self) -> tuple[ActiveSkillSummary, ...]:
        active: list[ActiveSkillSummary] = []
        for name in sorted(self._active):
            record = self._active[name]
            active.append(
                ActiveSkillSummary(
                    name=name,
                    scope=record.definition.scope,
                    location=str(record.definition.location),
                    user_messages_seen=record.user_messages_seen,
                    user_messages_remaining=self._remaining_messages(record) or 0,
                )
            )
        return tuple(active)

    def get(self, name: str) -> SkillDefinition:
        normalized = self._normalize_name(name)
        skill = self._catalog.get(normalized)
        if skill is None:
            raise SkillServiceError(f"unknown skill: {normalized}")
        return skill

    def is_active(self, name: str) -> bool:
        return self._normalize_name(name) in self._active

    def activate(self, name: str) -> SkillActionResult:
        skill = self.get(name)
        active = self._active.get(skill.name)
        if active is None:
            self._active[skill.name] = _ActiveSkill(definition=skill)
            active = self._active[skill.name]
            status = "activated"
        else:
            status = "already_active"
        return SkillActionResult(
            name=skill.name,
            status=status,
            description=skill.description,
            location=str(skill.location),
            scope=skill.scope,
            user_messages_seen=active.user_messages_seen,
            user_messages_remaining=self._remaining_messages(active),
        )

    def offload(self, name: str) -> SkillActionResult:
        skill = self.get(name)
        active = self._active.pop(skill.name, None)
        if active is None:
            raise SkillServiceError(f"skill is not active: {skill.name}")
        return SkillActionResult(
            name=skill.name,
            status="offloaded",
            description=skill.description,
            location=str(skill.location),
            scope=skill.scope,
            user_messages_seen=active.user_messages_seen,
            user_messages_remaining=0,
        )

    def advance_user_message(self) -> tuple[SkillActionResult, ...]:
        if self.max_user_messages <= 0 or not self._active:
            return ()
        offloaded: list[SkillActionResult] = []
        for name in list(self._active):
            active = self._active[name]
            active.user_messages_seen += 1
            if active.user_messages_seen >= self.max_user_messages:
                self._active.pop(name, None)
                offloaded.append(
                    SkillActionResult(
                        name=name,
                        status="auto_offloaded",
                        description=active.definition.description,
                        location=str(active.definition.location),
                        scope=active.definition.scope,
                        user_messages_seen=active.user_messages_seen,
                        user_messages_remaining=0,
                    )
                )
        return tuple(offloaded)

    def system_prompt_section(self) -> str:
        lines: list[str] = [
            "Skills:",
            "The following skills are discovered at session start.",
            "Use the skill_activate tool or /skill activate {name} when a task matches a skill description.",
            "Use the skill_offload tool or /skill offload {name} when a skill is no longer needed.",
            f"Skills are automatically offloaded after {self.max_user_messages} user messages for security.",
            "",
            "Available skills:",
        ]
        if self.catalog:
            for skill in self.list_skills():
                marker = "active" if skill.active else "inactive"
                remaining = (
                    f", remaining_user_messages={skill.user_messages_remaining}"
                    if skill.user_messages_remaining is not None
                    else ""
                )
                lines.append(
                    f"- {skill.name} [{marker}] ({skill.scope}) {skill.location}: {skill.description}{remaining}"
                )
        else:
                lines.append("- no skills discovered")

        active = self.active_skills()
        lines.extend(
            [
                "",
                "Activated skills:",
            ]
        )
        if not active:
            lines.append("- none")
        else:
            for record in active:
                skill = self.get(record.name)
                lines.extend(
                    [
                        f"--- {skill.name} ---",
                        f"scope: {skill.scope}",
                        f"location: {skill.location}",
                        skill.raw_text.strip(),
                        f"--- end {skill.name} ---",
                    ]
                )
                lines.append("")
        return "\n".join(lines).strip()

    def _discover_catalog(self) -> dict[str, SkillDefinition]:
        self._warnings: list[str] = []
        catalog: dict[str, SkillDefinition] = {}
        for scope, root in self._skill_roots():
            if not root.exists():
                continue
            for skill_dir in sorted(path for path in root.iterdir() if path.is_dir()):
                skill_file = skill_dir / "SKILL.md"
                if not skill_file.exists():
                    continue
                try:
                    skill = self._load_skill(skill_file, scope=scope)
                except SkillServiceError as exc:
                    self._warnings.append(str(exc))
                    continue
                if skill.name in catalog:
                    self._warnings.append(
                        f"duplicate skill name {skill.name} at {skill.location} shadowed by {catalog[skill.name].location}"
                    )
                    continue
                catalog[skill.name] = skill
        return catalog

    def _skill_roots(self) -> tuple[tuple[str, Path], ...]:
        return (
            ("project/agents", self.project_root / "agents" / "skills"),
            ("project/dot-skills", self.project_root / ".skills"),
            ("user", Path.home() / ".agents" / "skills"),
        )

    def _load_skill(self, path: Path, *, scope: str) -> SkillDefinition:
        raw_text = path.read_text(encoding="utf-8")
        frontmatter_text, body = self._split_skill_markdown(raw_text, path)
        try:
            frontmatter = yaml.safe_load(frontmatter_text) or {}
        except yaml.YAMLError as exc:
            raise SkillServiceError(f"invalid YAML in {path}: {exc}") from exc
        if not isinstance(frontmatter, dict):
            raise SkillServiceError(f"{path} must contain a mapping in the YAML frontmatter")

        name = str(frontmatter.get("name", "")).strip()
        description = str(frontmatter.get("description", "")).strip()
        if not name:
            raise SkillServiceError(f"{path} is missing required skill name")
        if not description:
            raise SkillServiceError(f"{path} is missing required skill description")
        if name != path.parent.name:
            self._warnings.append(f"skill name {name} does not match directory {path.parent.name} at {path}")

        return SkillDefinition(
            name=name,
            description=description,
            location=path.resolve(),
            scope=scope,
            raw_text=raw_text.strip(),
            frontmatter=frontmatter,
            body=body,
        )

    def _split_skill_markdown(self, text: str, path: Path) -> tuple[str, str]:
        lines = text.splitlines()
        if not lines or lines[0].strip() != "---":
            raise SkillServiceError(f"{path} must start with YAML frontmatter")
        end = None
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                end = index
                break
        if end is None:
            raise SkillServiceError(f"{path} must close YAML frontmatter with ---")
        frontmatter = "\n".join(lines[1:end])
        body = "\n".join(lines[end + 1 :]).strip()
        return frontmatter, body

    def _normalize_name(self, name: str) -> str:
        normalized = str(name).strip()
        if not normalized:
            raise SkillServiceError("skill name cannot be empty")
        return normalized

    def _remaining_messages(self, active: _ActiveSkill | None) -> int | None:
        if active is None:
            return None
        if self.max_user_messages <= 0:
            return None
        return max(0, self.max_user_messages - active.user_messages_seen)
