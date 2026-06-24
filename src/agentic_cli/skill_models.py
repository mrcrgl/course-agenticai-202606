from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    name: str
    description: str
    location: Path
    scope: str
    raw_text: str
    frontmatter: dict[str, Any]
    body: str


@dataclass(frozen=True, slots=True)
class SkillSummary:
    name: str
    description: str
    scope: str
    location: str
    active: bool
    user_messages_remaining: int | None


@dataclass(frozen=True, slots=True)
class ActiveSkillSummary:
    name: str
    scope: str
    location: str
    user_messages_seen: int
    user_messages_remaining: int


@dataclass(frozen=True, slots=True)
class SkillActionResult:
    name: str
    status: str
    description: str
    location: str
    scope: str
    user_messages_seen: int | None = None
    user_messages_remaining: int | None = None
