from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolSummary:
    name: str
    description: str
    available: bool


@dataclass(frozen=True, slots=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ToolExecutionResult:
    content: str
    metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class MCPServerStatus:
    key: str
    name: str
    url: str
    reachable: bool
    tool_count: int
    error: str | None = None
