from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

from .config_loader import load_agent_memory_strategies, load_agent_profile
from .config_models import AgentProfile
from .job_models import (
    JOB_STATUS_ERROR,
    JOB_STATUS_FINISHED,
    JOB_STATUS_RUNNING,
    JobRecord,
    JobRuntimeContext,
)
from .job_store import due_jobs, update_job
from .memory_store import prune_memory_records
from .qdrant_store import delete_points
from .task_processor import TaskExecutionProcessor
from .ui import render_status_line

QDRANT_MEMORY_COLLECTION = "agentic_memory"


class JobProcessor(Protocol):
    payload_type: str

    def run(
        self,
        job: JobRecord,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> dict[str, Any]: ...


class MemoryGcProcessor:
    payload_type = "memory-gc"

    def run(
        self,
        job: JobRecord,
        agent: AgentProfile,
        context: JobRuntimeContext,
    ) -> dict[str, Any]:
        strategy_slug = _optional_str(job.payload_params.get("strategy_slug"))
        strategies = load_agent_memory_strategies(context.config_dir, agent)
        if strategy_slug:
            strategies = tuple(strategy for strategy in strategies if strategy.slug == strategy_slug)

        pruned_records = 0
        pruned_points = 0
        processed_strategies: list[str] = []

        for strategy in strategies:
            processed_strategies.append(strategy.slug)
            removed_records = prune_memory_records(
                context.state_dir,
                agent_slug=agent.slug,
                strategy_slug=strategy.slug,
                max_items=strategy.retention.max_items,
                max_ttl=strategy.retention.max_ttl,
                prune_strategy=strategy.retention.prune_strategy,
            )
            pruned_records += len(removed_records)
            if not strategy.embedded:
                continue
            point_ids = [
                str(record.get("qdrant_point_id", "")).strip()
                for record in removed_records
                if str(record.get("qdrant_point_id", "")).strip()
            ]
            if not point_ids:
                continue
            delete_points(
                base_url=context.qdrant_url,
                api_key=context.api_key,
                collection_name=QDRANT_MEMORY_COLLECTION,
                point_ids=point_ids,
                timeout_seconds=context.timeout_seconds,
            )
            pruned_points += len(point_ids)

        return {
            "job_type": self.payload_type,
            "processed_strategies": processed_strategies,
            "pruned_records": pruned_records,
            "pruned_points": pruned_points,
        }


class JobRuntime:
    def __init__(self, *, state_dir: Path, config_dir: Path, context: JobRuntimeContext) -> None:
        self.state_dir = state_dir
        self.config_dir = config_dir
        self.context = context
        self._current_job: JobRecord | None = None
        self._processors = self._load_processors()

    def run_forever(self) -> int:
        try:
            while True:
                processed = self.run_once()
                if processed == 0:
                    time.sleep(0.5)
        except KeyboardInterrupt:
            if self._current_job is not None:
                self._mark_current_job_error("Interrupted by Ctrl+C")
            print(render_status_line("job runtime stopped"))
            return 0

    def run_once(self) -> int:
        processed = 0
        for job in due_jobs(self.state_dir):
            self.process_job(job)
            processed += 1
        return processed

    def process_job(self, job: JobRecord) -> None:
        processor = self._processors.get(job.payload_type)
        if processor is None:
            self._mark_job_error(job, f"unknown job payload type: {job.payload_type}")
            return

        try:
            agent = load_agent_profile(self.config_dir, job.agent_slug)
        except (FileNotFoundError, ValueError, KeyError) as exc:
            self._mark_job_error(job, f"agent load failed: {exc}")
            return

        started_at = int(time.time())
        running_job = _mark_running(job, started_at)
        running_job = update_job(self.state_dir, running_job, status=JOB_STATUS_RUNNING)
        self._current_job = running_job
        try:
            result = processor.run(running_job, agent, self.context)
        except KeyboardInterrupt:
            self._mark_current_job_error("Interrupted by Ctrl+C")
            raise
        except Exception as exc:
            self._mark_job_error(running_job, str(exc))
            return
        finally:
            self._current_job = None

        finished_at = int(time.time())
        execution = {
            "processor": processor.payload_type,
            "payload_type": running_job.payload_type,
            "payload_params": running_job.payload_params,
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_ms": max(0, (finished_at - started_at) * 1000),
            "result": result,
        }
        updated = _mark_finished(running_job, finished_at, execution)
        updated = update_job(self.state_dir, updated, status=JOB_STATUS_FINISHED)
        print(render_status_line(_job_log_line(updated, "finished")))

    def _mark_current_job_error(self, error_message: str) -> None:
        if self._current_job is None:
            return
        self._mark_job_error(self._current_job, error_message)

    def _mark_job_error(self, job: JobRecord, error_message: str) -> None:
        updated = update_job(
            self.state_dir,
            job,
            status=JOB_STATUS_ERROR,
            error_message=error_message,
            finished_at=int(time.time()),
            updated_at=int(time.time()),
            metadata=_merge_metadata(
                job.metadata,
                {
                    "error_message": error_message,
                    "payload_type": job.payload_type,
                    "payload_params": job.payload_params,
                },
            ),
        )
        print(render_status_line(_job_log_line(updated, "error")))

    def _load_processors(self) -> dict[str, JobProcessor]:
        processors: dict[str, JobProcessor] = {}
        for processor in (MemoryGcProcessor(), TaskExecutionProcessor()):
            processors[processor.payload_type] = processor
        return processors


def _mark_running(job: JobRecord, started_at: int) -> JobRecord:
    return replace(
        job,
        status=JOB_STATUS_RUNNING,
        started_at=started_at,
        finished_at=None,
        error_message=None,
        attempts=job.attempts + 1,
        metadata=_merge_metadata(job.metadata, {"started_at": started_at}),
        updated_at=started_at,
    )


def _mark_finished(job: JobRecord, finished_at: int, execution: dict[str, Any]) -> JobRecord:
    return replace(
        job,
        status=JOB_STATUS_FINISHED,
        finished_at=finished_at,
        error_message=None,
        metadata=_merge_metadata(job.metadata, {"execution": execution}),
        updated_at=finished_at,
    )


def _merge_metadata(existing: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    merged = dict(existing)
    merged.update(updates)
    return merged


def _job_log_line(job: JobRecord, status: str) -> str:
    return (
        f"job {job.id} {status}: "
        f"payload_type={job.payload_type} payload_params={job.payload_params}"
    )


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
