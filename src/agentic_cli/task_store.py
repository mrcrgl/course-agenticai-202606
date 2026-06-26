from __future__ import annotations

import re
import time
from dataclasses import replace
from pathlib import Path
from typing import Any
from uuid import uuid4

from .task_models import (
    TASK_STEP_VALIDATE,
    Task,
    TaskState,
    TaskStateTransition,
)
from .yaml_store import read_yaml, write_yaml


class TaskStoreError(RuntimeError):
    pass


_SEGMENT_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def tasks_root(state_dir: Path) -> Path:
    return state_dir / "tasks"


def task_dir(state_dir: Path, agent_slug: str, task_id: str) -> Path:
    _validate_segment(agent_slug, field_name="agent_slug")
    _validate_segment(task_id, field_name="task_id")
    return tasks_root(state_dir) / agent_slug / task_id


def create_task(
    state_dir: Path,
    *,
    agent_slug: str,
    objective: str,
    metadata: dict[str, Any] | None = None,
) -> tuple[Task, TaskState]:
    timestamp = int(time.time())
    task = Task(
        task_id=uuid4().hex,
        agent_slug=agent_slug,
        objective=objective,
        created_at=timestamp,
        updated_at=timestamp,
        metadata=dict(metadata or {}),
    )
    state = TaskState(task_id=task.task_id, current_step=TASK_STEP_VALIDATE)
    write_task(state_dir, task)
    write_task_state(state_dir, agent_slug, state)
    return task, state


def read_task(state_dir: Path, agent_slug: str, task_id: str) -> Task:
    data = read_yaml(task_dir(state_dir, agent_slug, task_id) / "task.yaml")
    if not isinstance(data, dict):
        raise TaskStoreError(f"task {task_id} must contain a mapping")
    return _validate_task(Task.from_dict(data))


def read_task_state(state_dir: Path, agent_slug: str, task_id: str) -> TaskState:
    data = read_yaml(task_dir(state_dir, agent_slug, task_id) / "state.yaml")
    if not isinstance(data, dict):
        raise TaskStoreError(f"task state {task_id} must contain a mapping")
    return _validate_state(TaskState.from_dict(data))


def write_task(state_dir: Path, task: Task) -> None:
    write_yaml(task_dir(state_dir, task.agent_slug, task.task_id) / "task.yaml", task.to_dict())


def write_task_state(state_dir: Path, agent_slug: str, state: TaskState) -> None:
    write_yaml(task_dir(state_dir, agent_slug, state.task_id) / "state.yaml", state.to_dict())


def append_transition(
    state_dir: Path,
    *,
    agent_slug: str,
    state: TaskState,
    step: str,
    execution_state: str,
    state_payload: dict[str, Any] | None = None,
    error_message: str | None = None,
    next_step: str | None = None,
    result: Any | None = None,
) -> TaskState:
    transition = TaskStateTransition(
        step=step,
        execution_state=execution_state,
        created_at=int(time.time()),
        state_payload=dict(state_payload or {}),
        error_message=error_message,
    )
    updated = replace(
        state,
        current_step=next_step if next_step is not None else state.current_step,
        state_transitions=(*state.state_transitions, transition),
        result=result if result is not None else state.result,
    )
    write_task_state(state_dir, agent_slug, updated)
    return updated


def update_task_timestamp(state_dir: Path, task: Task) -> Task:
    updated = replace(task, updated_at=int(time.time()))
    write_task(state_dir, updated)
    return updated


def list_tasks(state_dir: Path, *, agent_slug: str | None = None) -> list[Task]:
    records: list[Task] = []
    for path in _task_paths(state_dir, agent_slug=agent_slug):
        data = read_yaml(path)
        if isinstance(data, dict):
            try:
                records.append(_validate_task(Task.from_dict(data)))
            except (KeyError, TypeError, ValueError):
                continue
    records.sort(key=lambda task: (task.created_at, task.task_id))
    return records


def latest_transition_for_step(state: TaskState, step: str) -> TaskStateTransition | None:
    for transition in reversed(state.state_transitions):
        if transition.step == step:
            return transition
    return None


def _task_paths(state_dir: Path, *, agent_slug: str | None = None) -> list[Path]:
    root = tasks_root(state_dir)
    if not root.exists():
        return []
    if agent_slug is not None:
        _validate_segment(agent_slug, field_name="agent_slug")
        directory = root / agent_slug
        if not directory.exists():
            return []
        return sorted(directory.glob("*/task.yaml"))
    return sorted(root.glob("*/*/task.yaml"))


def _validate_task(task: Task) -> Task:
    _validate_segment(task.agent_slug, field_name="agent_slug")
    _validate_segment(task.task_id, field_name="task_id")
    if not task.objective:
        raise TaskStoreError("task objective cannot be empty")
    return task


def _validate_state(state: TaskState) -> TaskState:
    _validate_segment(state.task_id, field_name="task_id")
    if not state.current_step:
        raise TaskStoreError("task current_step cannot be empty")
    return state


def _validate_segment(value: str, *, field_name: str) -> None:
    if not _SEGMENT_PATTERN.fullmatch(value):
        raise TaskStoreError(f"{field_name} must contain only letters, numbers, dashes, or underscores")
