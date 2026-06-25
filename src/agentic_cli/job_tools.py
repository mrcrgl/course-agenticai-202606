from __future__ import annotations

from pathlib import Path
from typing import Any

from .config_models import AgentProfile
from .job_models import JobSummary
from .job_store import create_job, find_jobs, list_jobs
from .tool_definitions import BuiltinToolDefinition
from .tool_models import ToolExecutionResult


def job_tool_definitions() -> tuple[BuiltinToolDefinition, ...]:
    return (
        BuiltinToolDefinition(
            name="job_schedule_now",
            description="Schedule a job for the active agent to run as soon as possible.",
            parameters={
                "type": "object",
                "properties": {
                    "payload_type": {"type": "string"},
                    "payload_params": {"type": "object"},
                    "metadata": {"type": "object"},
                },
                "required": ["payload_type"],
                "additionalProperties": False,
            },
            handler=_tool_job_schedule_now,
        ),
        BuiltinToolDefinition(
            name="job_schedule_at",
            description="Schedule a job for the active agent at a specific unix timestamp.",
            parameters={
                "type": "object",
                "properties": {
                    "payload_type": {"type": "string"},
                    "payload_params": {"type": "object"},
                    "metadata": {"type": "object"},
                    "scheduled_at": {"type": "integer"},
                },
                "required": ["payload_type", "scheduled_at"],
                "additionalProperties": False,
            },
            handler=_tool_job_schedule_at,
        ),
        BuiltinToolDefinition(
            name="job_list",
            description="List jobs for the active agent.",
            parameters={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=_tool_job_list,
        ),
        BuiltinToolDefinition(
            name="job_find",
            description="Find jobs for the active agent by status and/or payload type.",
            parameters={
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": ["pending", "running", "finished", "error"],
                    },
                    "payload_type": {"type": "string"},
                },
                "additionalProperties": False,
            },
            handler=_tool_job_find,
        ),
    )


def _tool_job_schedule_now(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    return _schedule_job(state_dir, agent, arguments, scheduled_at=None)


def _tool_job_schedule_at(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    scheduled_at = int(arguments["scheduled_at"])
    return _schedule_job(state_dir, agent, arguments, scheduled_at=scheduled_at)


def _schedule_job(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    *,
    scheduled_at: int | None,
) -> ToolExecutionResult:
    if agent is None:
        raise RuntimeError("job tools require an active agent")
    payload_type = str(arguments["payload_type"]).strip()
    payload_params = arguments.get("payload_params") or {}
    metadata = arguments.get("metadata") or {}
    if not isinstance(payload_params, dict):
        raise RuntimeError("payload_params must be an object")
    if not isinstance(metadata, dict):
        raise RuntimeError("metadata must be an object")
    record = create_job(
        state_dir,
        agent_slug=agent.slug,
        payload_type=payload_type,
        payload_params=payload_params,
        scheduled_at=scheduled_at,
        metadata=metadata,
    )
    payload = {
        "id": record.id,
        "agent_slug": record.agent_slug,
        "payload_type": record.payload_type,
        "status": record.status,
        "scheduled_at": record.scheduled_at,
        "created_at": record.created_at,
    }
    return _render_result(payload)


def _tool_job_list(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    del arguments
    if agent is None:
        raise RuntimeError("job tools require an active agent")
    records = list_jobs(state_dir, agent_slug=agent.slug)
    payload = {
        "agent_slug": agent.slug,
        "count": len(records),
        "jobs": [JobSummary.from_record(record).to_dict() for record in records],
    }
    return _render_result(payload)


def _tool_job_find(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    if agent is None:
        raise RuntimeError("job tools require an active agent")
    status = _optional_str(arguments.get("status"))
    payload_type = _optional_str(arguments.get("payload_type"))
    records = find_jobs(
        state_dir,
        agent_slug=agent.slug,
        status=status,
        payload_type=payload_type,
    )
    payload = {
        "agent_slug": agent.slug,
        "count": len(records),
        "jobs": [JobSummary.from_record(record).to_dict() for record in records],
    }
    return _render_result(payload)


def _render_result(payload: dict[str, Any]) -> ToolExecutionResult:
    import yaml

    content = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).strip()
    return ToolExecutionResult(content=content, metadata=payload)


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
