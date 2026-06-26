from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

TASK_STEP_VALIDATE = "validate"
TASK_STEP_PROCESS = "process"
TASK_STEP_FINALIZE = "finalize"
TASK_STEP_DONE = "done"
TASK_STEP_ERROR = "error"
TASK_STEPS = (TASK_STEP_VALIDATE, TASK_STEP_PROCESS, TASK_STEP_FINALIZE)


@dataclass(frozen=True, slots=True)
class Task:
    task_id: str
    agent_slug: str
    objective: str
    created_at: int
    updated_at: int
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "agent_slug": self.agent_slug,
            "objective": self.objective,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Task":
        return cls(
            task_id=str(data["task_id"]).strip(),
            agent_slug=str(data["agent_slug"]).strip(),
            objective=str(data["objective"]).strip(),
            created_at=int(data.get("created_at", 0)),
            updated_at=int(data.get("updated_at", 0)),
            metadata=_as_dict(data.get("metadata", {})),
        )


@dataclass(frozen=True, slots=True)
class TaskStateTransition:
    step: str
    execution_state: str
    created_at: int
    state_payload: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "execution_state": self.execution_state,
            "created_at": self.created_at,
            "state_payload": self.state_payload,
            "error_message": self.error_message,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskStateTransition":
        return cls(
            step=str(data["step"]).strip(),
            execution_state=str(data["execution_state"]).strip(),
            created_at=int(data.get("created_at", 0)),
            state_payload=_as_dict(data.get("state_payload", {})),
            error_message=_as_optional_str(data.get("error_message")),
        )


@dataclass(frozen=True, slots=True)
class TaskState:
    task_id: str
    current_step: str
    state_transitions: tuple[TaskStateTransition, ...] = ()
    result: Any = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "current_step": self.current_step,
            "state_transitions": [transition.to_dict() for transition in self.state_transitions],
            "result": self.result,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskState":
        transitions = data.get("state_transitions", ())
        if not isinstance(transitions, list):
            transitions = []
        return cls(
            task_id=str(data["task_id"]).strip(),
            current_step=str(data.get("current_step", TASK_STEP_VALIDATE)).strip(),
            state_transitions=tuple(
                TaskStateTransition.from_dict(item)
                for item in transitions
                if isinstance(item, dict)
            ),
            result=data.get("result", {}),
        )


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
