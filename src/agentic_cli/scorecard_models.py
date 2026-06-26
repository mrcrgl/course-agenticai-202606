from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ScorecardReplyEvent:
    agent_slug: str
    turn: int
    messages: list[dict[str, Any]]
    assistant_message: str
    tool_trace: list[dict[str, Any]]
    tools_available: int
    started_at: float
    first_token_at: float | None
    finished_at: float
    usage: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class ScorecardCheckResult:
    slug: str
    score: float
    weight: float
    value: Any
    sampled: bool
    skipped: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "weight": self.weight,
            "value": self.value,
            "sampled": self.sampled,
            "skipped": self.skipped,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class ScorecardResult:
    timestamp: int
    event: str
    agent_slug: str
    turn: int
    scorecard_slug: str
    scorecard_name: str
    score: float
    status: str
    metrics: dict[str, Any]
    checks: tuple[ScorecardCheckResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "event": self.event,
            "agent_slug": self.agent_slug,
            "turn": self.turn,
            "scorecard_slug": self.scorecard_slug,
            "scorecard_name": self.scorecard_name,
            "score": self.score,
            "status": self.status,
            "metrics": self.metrics,
            "checks": {check.slug: check.to_dict() for check in self.checks},
        }
