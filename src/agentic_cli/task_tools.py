from __future__ import annotations

from pathlib import Path
from typing import Any

from .config_models import AgentProfile
from .job_store import create_job
from .task_store import TaskStoreError, create_task, list_tasks, read_task_state
from .tool_definitions import BuiltinToolDefinition
from .tool_models import ToolExecutionResult


def task_tool_definitions() -> tuple[BuiltinToolDefinition, ...]:
    return (
        BuiltinToolDefinition(
            name="task_create",
            description="Create a task for the active agent without scheduling execution.",
            parameters={
                "type": "object",
                "properties": {
                    "objective": {"type": "string"},
                    "metadata": {"type": "object"},
                },
                "required": ["objective"],
                "additionalProperties": False,
            },
            handler=_tool_task_create,
        ),
        BuiltinToolDefinition(
            name="task_list",
            description="List tasks for the active agent.",
            parameters={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=_tool_task_list,
        ),
        BuiltinToolDefinition(
            name="task_schedule",
            description="Create a task and schedule it for background execution.",
            parameters={
                "type": "object",
                "properties": {
                    "objective": {"type": "string"},
                    "metadata": {"type": "object"},
                },
                "required": ["objective"],
                "additionalProperties": False,
            },
            handler=_tool_task_schedule,
        ),
    )


def _tool_task_create(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    task, state = _create_task_from_arguments(state_dir, agent, arguments)
    return _render_result(
        {
            "task": task.to_dict(),
            "state": state.to_dict(),
            "scheduled": False,
        }
    )


def _tool_task_list(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    del arguments
    if agent is None:
        raise RuntimeError("task tools require an active agent")
    tasks = list_tasks(state_dir, agent_slug=agent.slug)
    return _render_result(
        {
            "agent_slug": agent.slug,
            "count": len(tasks),
            "tasks": [_task_with_state(state_dir, task) for task in tasks],
        }
    )


def _tool_task_schedule(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
    _: Any = None,
) -> ToolExecutionResult:
    task, state = _create_task_from_arguments(state_dir, agent, arguments)
    job = create_job(
        state_dir,
        agent_slug=task.agent_slug,
        payload_type="task-execute",
        payload_params={"task_id": task.task_id},
        metadata={"scheduled_by": "task_schedule"},
    )
    return _render_result(
        {
            "task": task.to_dict(),
            "state": state.to_dict(),
            "scheduled": True,
            "job": {
                "id": job.id,
                "status": job.status,
                "payload_type": job.payload_type,
                "payload_params": job.payload_params,
                "scheduled_at": job.scheduled_at,
            },
        }
    )


def _create_task_from_arguments(
    state_dir: Path,
    agent: AgentProfile | None,
    arguments: dict[str, Any],
):
    if agent is None:
        raise RuntimeError("task tools require an active agent")
    objective = str(arguments["objective"]).strip()
    if not objective:
        raise RuntimeError("objective cannot be empty")
    metadata = arguments.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise RuntimeError("metadata must be an object")
    return create_task(
        state_dir,
        agent_slug=agent.slug,
        objective=objective,
        metadata=metadata,
    )


def _task_with_state(state_dir: Path, task) -> dict[str, Any]:
    payload = {"task": task.to_dict()}
    try:
        payload["state"] = read_task_state(state_dir, task.agent_slug, task.task_id).to_dict()
    except (FileNotFoundError, TaskStoreError, KeyError, TypeError, ValueError) as exc:
        payload["state_error"] = str(exc)
    return payload


def _render_result(payload: dict[str, Any]) -> ToolExecutionResult:
    import yaml

    content = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).strip()
    return ToolExecutionResult(content=content, metadata=payload)
