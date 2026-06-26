from __future__ import annotations

import json
import time
from typing import Any

import yaml

from .config_loader import load_base_system_prompt
from .config_models import AgentProfile
from .job_models import JobRecord, JobRuntimeContext
from .job_store import create_job
from .memory_service import MemoryManager
from .prompt_builder import build_system_prompt
from .skills_service import SkillService
from .task_models import (
    TASK_STEP_DONE,
    TASK_STEP_ERROR,
    TASK_STEP_FINALIZE,
    TASK_STEP_PROCESS,
    TASK_STEP_VALIDATE,
    TASK_STEPS,
    Task,
    TaskState,
)
from .task_store import (
    append_transition,
    latest_transition_for_step,
    read_task,
    read_task_state,
    update_task_timestamp,
)
from .tool_models import ToolCall
from .tool_port import ToolPort
from .transport import request_chat_completion


class TaskExecutionProcessor:
    payload_type = "task-execute"

    def run(
        self,
        job: JobRecord,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> dict[str, Any]:
        task_id = str(job.payload_params.get("task_id", "")).strip()
        if not task_id:
            raise RuntimeError("task-execute job requires payload_params.task_id")

        task = read_task(context.state_dir, agent.slug, task_id)
        state = read_task_state(context.state_dir, agent.slug, task_id)
        if state.current_step in {TASK_STEP_DONE, TASK_STEP_ERROR}:
            return {
                "task_id": task.task_id,
                "current_step": state.current_step,
                "rescheduled": False,
                "status": "noop",
            }

        if state.current_step not in TASK_STEPS:
            raise RuntimeError(f"unknown task step: {state.current_step}")

        if _step_done(state, state.current_step):
            state = append_transition(
                context.state_dir,
                agent_slug=agent.slug,
                state=state,
                step=state.current_step,
                execution_state="skipped",
                state_payload={"reason": "step already completed"},
                next_step=_next_step(state.current_step),
            )
        else:
            state = self._run_current_step(task, state, agent, context)

        update_task_timestamp(context.state_dir, task)
        rescheduled = False
        if state.current_step not in {TASK_STEP_DONE, TASK_STEP_ERROR}:
            create_job(
                context.state_dir,
                agent_slug=agent.slug,
                payload_type=self.payload_type,
                payload_params={"task_id": task.task_id},
                metadata={"rescheduled_by": self.payload_type, "current_step": state.current_step},
            )
            rescheduled = True

        return {
            "task_id": task.task_id,
            "current_step": state.current_step,
            "rescheduled": rescheduled,
            "result": state.result,
        }

    def _run_current_step(
        self,
        task: Task,
        state: TaskState,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> TaskState:
        if state.current_step == TASK_STEP_VALIDATE:
            return self._run_validate(task, state, agent, context)
        if state.current_step == TASK_STEP_PROCESS:
            return self._run_process(task, state, agent, context)
        if state.current_step == TASK_STEP_FINALIZE:
            return self._run_finalize(task, state, agent, context)
        raise RuntimeError(f"unsupported task step: {state.current_step}")

    def _run_validate(
        self,
        task: Task,
        state: TaskState,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> TaskState:
        skills = SkillService.discover(
            project_root=context.config_dir.parent,
            max_user_messages=context.skill_max_user_messages,
        )
        tools = ToolPort(
            config_dir=context.config_dir,
            state_dir=context.state_dir,
            timeout_seconds=context.timeout_seconds,
            skill_service=skills,
        )
        capability_text = _render_process_capabilities(
            tools.list_tools_for_policies(agent.task_tool_policy)
        )
        response_text = _request_step_text(
            context=context,
            agent=agent,
            task=task,
            state=state,
            step=TASK_STEP_VALIDATE,
            instructions=(
                "Validate whether the task objective fits the active agent role, boundaries, and capabilities. "
                "The following capabilities are available later in the process step, but cannot be executed now. "
                "Consider them when deciding whether the task can be executed. "
                f"\n\nProcess-step capabilities:\n{capability_text}\n\n"
                "Do not reject a task merely because it needs external data if an available process-step tool can fetch or store that data. "
                "Return YAML only with: accepted: true|false, reason: string."
            ),
            tools=None,
        )
        parsed = _parse_yaml_mapping(response_text)
        accepted = _as_bool(parsed.get("accepted", False))
        next_step = TASK_STEP_PROCESS if accepted else TASK_STEP_ERROR
        return append_transition(
            context.state_dir,
            agent_slug=agent.slug,
            state=state,
            step=TASK_STEP_VALIDATE,
            execution_state="done" if accepted else "error",
            state_payload={"raw_output": response_text, "parsed": parsed},
            error_message=None if accepted else str(parsed.get("reason", "task rejected")),
            next_step=next_step,
        )

    def _run_process(
        self,
        task: Task,
        state: TaskState,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> TaskState:
        skills = SkillService.discover(
            project_root=context.config_dir.parent,
            max_user_messages=context.skill_max_user_messages,
        )
        tools = ToolPort(
            config_dir=context.config_dir,
            state_dir=context.state_dir,
            timeout_seconds=context.timeout_seconds,
            skill_service=skills,
        )
        messages = _task_messages(
            context=context,
            agent=agent,
            task=task,
            state=state,
            skills_section=skills.system_prompt_section(),
            instructions=(
                "Execute the task objective. Use available tools only when they materially help. "
                "Return YAML only with: result: object, summary: string."
            ),
        )
        messages = _inject_memory(context, agent, task.objective, messages)
        tool_specs = tools.openai_tool_specs_for_policies(agent.task_tool_policy)
        response = _run_tool_enabled_completion(
            context=context,
            agent=agent,
            messages=messages,
            tools=tools,
            tool_specs=tool_specs,
        )
        parsed = _parse_yaml_mapping(response["content"])
        result = parsed.get("result", {"summary": str(parsed.get("summary", response["content"])).strip()})
        return append_transition(
            context.state_dir,
            agent_slug=agent.slug,
            state=state,
            step=TASK_STEP_PROCESS,
            execution_state="done",
            state_payload={
                "raw_output": response["content"],
                "parsed": parsed,
                "tool_trace": response["tool_trace"],
            },
            next_step=TASK_STEP_FINALIZE,
            result=result,
        )

    def _run_finalize(
        self,
        task: Task,
        state: TaskState,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> TaskState:
        payload = {
            "task_id": task.task_id,
            "objective": task.objective,
            "finished_at": int(time.time()),
            "result": state.result,
        }
        return append_transition(
            context.state_dir,
            agent_slug=agent.slug,
            state=state,
            step=TASK_STEP_FINALIZE,
            execution_state="done",
            state_payload={"log": payload},
            next_step=TASK_STEP_DONE,
        )


def _run_tool_enabled_completion(
    *,
    context: JobRuntimeContext,
    agent: AgentProfile,
    messages: list[dict[str, Any]],
    tools: ToolPort,
    tool_specs: list[dict[str, Any]],
) -> dict[str, Any]:
    conversation = list(messages)
    tool_trace: list[dict[str, Any]] = []
    for _ in range(16):
        response = request_chat_completion(
            api_base_url=context.api_base_url,
            api_key=context.api_key,
            model=context.model or agent.model,
            messages=conversation,
            tools=tool_specs,
            timeout_seconds=context.timeout_seconds,
        )
        message = _extract_message(response)
        conversation.append(message)
        tool_calls = _extract_tool_calls(message)
        if not tool_calls:
            return {
                "content": str(message.get("content") or ""),
                "tool_trace": tool_trace,
            }
        for call in tool_calls:
            result = tools.execute_with_policies(
                agent,
                call.name,
                call.arguments,
                agent.task_tool_policy,
            )
            tool_trace.append(
                {
                    "tool_call_id": call.id,
                    "name": call.name,
                    "arguments": call.arguments,
                    "content": result.content,
                }
            )
            if result.metadata.get("status") in {
                "activated",
                "already_active",
                "offloaded",
            }:
                base_prompt = load_base_system_prompt(context.config_dir)
                conversation[0] = {
                    "role": "system",
                    "content": build_system_prompt(
                        base_prompt,
                        agent,
                        skills_section=tools.skill_service.system_prompt_section(),
                    ),
                }
            conversation.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result.content,
                }
            )
    raise RuntimeError("task process tool call limit exceeded")


def _request_step_text(
    *,
    context: JobRuntimeContext,
    agent: AgentProfile,
    task: Task,
    state: TaskState,
    step: str,
    instructions: str,
    tools: list[dict[str, Any]] | None,
) -> str:
    messages = _task_messages(
        context=context,
        agent=agent,
        task=task,
        state=state,
        skills_section="",
        instructions=instructions,
    )
    messages = _inject_memory(context, agent, task.objective, messages)
    response = request_chat_completion(
        api_base_url=context.api_base_url,
        api_key=context.api_key,
        model=context.model or agent.model,
        messages=messages,
        tools=tools,
        timeout_seconds=context.timeout_seconds,
    )
    return str(_extract_message(response).get("content") or "")


def _task_messages(
    *,
    context: JobRuntimeContext,
    agent: AgentProfile,
    task: Task,
    state: TaskState,
    skills_section: str,
    instructions: str,
) -> list[dict[str, Any]]:
    base_prompt = load_base_system_prompt(context.config_dir)
    system_prompt = build_system_prompt(base_prompt, agent, skills_section=skills_section)
    state_payload = yaml.safe_dump(state.to_dict(), sort_keys=False, allow_unicode=True).strip()
    task_payload = yaml.safe_dump(task.to_dict(), sort_keys=False, allow_unicode=True).strip()
    return [
        {"role": "system", "content": system_prompt},
        {"role": "system", "content": instructions},
        {"role": "system", "content": f"Task:\n{task_payload}"},
        {"role": "system", "content": f"Task state:\n{state_payload}"},
        {"role": "user", "content": task.objective},
    ]


def _inject_memory(
    context: JobRuntimeContext,
    agent: AgentProfile,
    user_message: str,
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    base_prompt = load_base_system_prompt(context.config_dir)
    memory = MemoryManager(
        config_dir=context.config_dir,
        state_dir=context.state_dir,
        agent=agent,
        base_prompt=base_prompt,
        model=context.model or agent.model,
        embedding_model=context.embedding_model,
        api_base_url=context.api_base_url,
        api_key=context.api_key,
        qdrant_url=context.qdrant_url,
        timeout_seconds=context.timeout_seconds,
    )
    return messages[:1] + memory.injection_messages(user_message) + messages[1:]


def _extract_message(response: dict[str, Any]) -> dict[str, Any]:
    choices = response.get("choices") or []
    if not choices:
        return {"role": "assistant", "content": ""}
    message = choices[0].get("message") or {}
    return message if isinstance(message, dict) else {"role": "assistant", "content": ""}


def _extract_tool_calls(message: dict[str, Any]) -> list[ToolCall]:
    raw_calls = message.get("tool_calls") or []
    if not isinstance(raw_calls, list):
        return []
    calls: list[ToolCall] = []
    for raw_call in raw_calls:
        if not isinstance(raw_call, dict):
            continue
        function = raw_call.get("function") or {}
        if not isinstance(function, dict):
            continue
        arguments = function.get("arguments") or "{}"
        try:
            parsed_args = json.loads(str(arguments))
        except json.JSONDecodeError:
            parsed_args = {}
        calls.append(
            ToolCall(
                id=str(raw_call.get("id", "")),
                name=str(function.get("name", "")).strip(),
                arguments=parsed_args if isinstance(parsed_args, dict) else {},
            )
        )
    return calls


def _parse_yaml_mapping(text: str) -> dict[str, Any]:
    try:
        parsed = yaml.safe_load(text) if text.strip() else {}
    except yaml.YAMLError:
        return {"raw": text}
    return parsed if isinstance(parsed, dict) else {"raw": text}


def _render_process_capabilities(tools: tuple[Any, ...]) -> str:
    capabilities = [
        {
            "name": tool.name,
            "description": tool.description,
            "available": tool.available,
        }
        for tool in tools
        if getattr(tool, "available", False)
    ]
    if not capabilities:
        return "- no tools available"
    return yaml.safe_dump(capabilities, sort_keys=False, allow_unicode=True).strip()


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "on", "accepted"}
    return bool(value)


def _step_done(state: TaskState, step: str) -> bool:
    transition = latest_transition_for_step(state, step)
    return transition is not None and transition.execution_state == "done"


def _next_step(step: str) -> str:
    if step == TASK_STEP_VALIDATE:
        return TASK_STEP_PROCESS
    if step == TASK_STEP_PROCESS:
        return TASK_STEP_FINALIZE
    if step == TASK_STEP_FINALIZE:
        return TASK_STEP_DONE
    return TASK_STEP_ERROR
