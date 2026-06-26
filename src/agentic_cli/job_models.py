from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

JOB_STATUS_PENDING = "pending"
JOB_STATUS_RUNNING = "running"
JOB_STATUS_FINISHED = "finished"
JOB_STATUS_ERROR = "error"
JOB_STATUSES = (
    JOB_STATUS_PENDING,
    JOB_STATUS_RUNNING,
    JOB_STATUS_FINISHED,
    JOB_STATUS_ERROR,
)


@dataclass(frozen=True, slots=True)
class JobRecord:
    id: str
    agent_slug: str
    payload_type: str
    payload_params: dict[str, Any]
    status: str
    created_at: int
    scheduled_at: int | None
    started_at: int | None
    finished_at: int | None
    error_message: str | None
    attempts: int
    metadata: dict[str, Any] = field(default_factory=dict)
    updated_at: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "agent_slug": self.agent_slug,
            "payload_type": self.payload_type,
            "payload_params": self.payload_params,
            "status": self.status,
            "created_at": self.created_at,
            "scheduled_at": self.scheduled_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error_message": self.error_message,
            "attempts": self.attempts,
            "metadata": self.metadata,
        }
        if self.updated_at is not None:
            data["updated_at"] = self.updated_at
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "JobRecord":
        return cls(
            id=str(data["id"]).strip(),
            agent_slug=str(data["agent_slug"]).strip(),
            payload_type=str(data["payload_type"]).strip(),
            payload_params=_as_dict(data.get("payload_params", {})),
            status=str(data.get("status", JOB_STATUS_PENDING)).strip(),
            created_at=int(data.get("created_at", 0)),
            scheduled_at=_as_optional_int(data.get("scheduled_at")),
            started_at=_as_optional_int(data.get("started_at")),
            finished_at=_as_optional_int(data.get("finished_at")),
            error_message=_as_optional_str(data.get("error_message")),
            attempts=int(data.get("attempts", 0)),
            metadata=_as_dict(data.get("metadata", {})),
            updated_at=_as_optional_int(data.get("updated_at")),
        )


@dataclass(frozen=True, slots=True)
class JobSummary:
    id: str
    agent_slug: str
    payload_type: str
    status: str
    scheduled_at: int | None
    created_at: int
    attempts: int
    error_message: str | None = None

    @classmethod
    def from_record(cls, record: JobRecord) -> "JobSummary":
        return cls(
            id=record.id,
            agent_slug=record.agent_slug,
            payload_type=record.payload_type,
            status=record.status,
            scheduled_at=record.scheduled_at,
            created_at=record.created_at,
            attempts=record.attempts,
            error_message=record.error_message,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "agent_slug": self.agent_slug,
            "payload_type": self.payload_type,
            "status": self.status,
            "scheduled_at": self.scheduled_at,
            "created_at": self.created_at,
            "attempts": self.attempts,
            "error_message": self.error_message,
        }


@dataclass(frozen=True, slots=True)
class JobRuntimeContext:
    config_dir: Path
    state_dir: Path
    api_base_url: str
    api_key: str
    model: str
    embedding_model: str
    qdrant_url: str
    timeout_seconds: float
    skill_max_user_messages: int


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def _as_optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _as_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
