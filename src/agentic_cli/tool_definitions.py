from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .config_models import AgentProfile
from .skills_service import SkillService
from .tool_models import ToolExecutionResult


class ToolHandler(Protocol):
    def __call__(
        self,
        state_dir: Path,
        agent: AgentProfile | None,
        arguments: dict[str, Any],
        skill_service: SkillService | None = None,
    ) -> ToolExecutionResult: ...


@dataclass(frozen=True, slots=True)
class BuiltinToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler
