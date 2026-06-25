from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from .job_models import (
    JOB_STATUS_PENDING,
    JOB_STATUSES,
    JobRecord,
)
from .yaml_store import read_yaml, write_yaml


class JobStoreError(RuntimeError):
    pass


_SEGMENT_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def jobs_root(state_dir: Path) -> Path:
    return state_dir / "jobs"


def job_agent_dir(state_dir: Path, agent_slug: str) -> Path:
    _validate_segment(agent_slug, field_name="agent_slug")
    return jobs_root(state_dir) / agent_slug


def job_path(state_dir: Path, agent_slug: str, job_id: str) -> Path:
    _validate_segment(job_id, field_name="job_id")
    return job_agent_dir(state_dir, agent_slug) / f"{job_id}.yaml"


def create_job(
    state_dir: Path,
    *,
    agent_slug: str,
    payload_type: str,
    payload_params: dict[str, Any] | None = None,
    scheduled_at: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> JobRecord:
    timestamp = int(time.time())
    record = JobRecord(
        id=uuid4().hex,
        agent_slug=agent_slug,
        payload_type=payload_type,
        payload_params=dict(payload_params or {}),
        status=JOB_STATUS_PENDING,
        created_at=timestamp,
        scheduled_at=scheduled_at if scheduled_at is not None else timestamp,
        started_at=None,
        finished_at=None,
        error_message=None,
        attempts=0,
        metadata=dict(metadata or {}),
        updated_at=timestamp,
    )
    write_job(state_dir, record)
    return record


def read_job(state_dir: Path, agent_slug: str, job_id: str) -> JobRecord:
    data = read_yaml(job_path(state_dir, agent_slug, job_id))
    if not isinstance(data, dict):
        raise JobStoreError(f"job {job_id} must contain a mapping")
    return _validate_record(JobRecord.from_dict(data))


def write_job(state_dir: Path, record: JobRecord) -> None:
    write_yaml(job_path(state_dir, record.agent_slug, record.id), record.to_dict())


def save_job(state_dir: Path, record: JobRecord) -> JobRecord:
    write_job(state_dir, record)
    return record


def update_job(
    state_dir: Path,
    record: JobRecord,
    **changes: Any,
) -> JobRecord:
    data = record.to_dict()
    data.update(changes)
    updated = _validate_record(JobRecord.from_dict(data))
    write_job(state_dir, updated)
    return updated


def list_jobs(
    state_dir: Path,
    *,
    agent_slug: str | None = None,
) -> list[JobRecord]:
    records: list[JobRecord] = []
    for path in _job_paths(state_dir, agent_slug=agent_slug):
        data = read_yaml(path)
        if isinstance(data, dict):
            try:
                records.append(_validate_record(JobRecord.from_dict(data)))
            except (KeyError, TypeError, ValueError):
                continue
    records.sort(key=lambda record: (record.created_at, record.id))
    return records


def find_jobs(
    state_dir: Path,
    *,
    agent_slug: str | None = None,
    status: str | None = None,
    payload_type: str | None = None,
) -> list[JobRecord]:
    records = list_jobs(state_dir, agent_slug=agent_slug)
    result: list[JobRecord] = []
    for record in records:
        if status and record.status != status:
            continue
        if payload_type and record.payload_type != payload_type:
            continue
        result.append(record)
    return result


def due_jobs(state_dir: Path, *, now: int | None = None) -> list[JobRecord]:
    current_time = int(time.time()) if now is None else now
    records = list_jobs(state_dir)
    result = [
        record
        for record in records
        if record.status == JOB_STATUS_PENDING
        and (record.scheduled_at is None or record.scheduled_at <= current_time)
    ]
    result.sort(key=lambda record: (record.scheduled_at or 0, record.created_at, record.id))
    return result


def _job_paths(state_dir: Path, *, agent_slug: str | None = None) -> list[Path]:
    root = jobs_root(state_dir)
    if not root.exists():
        return []
    if agent_slug is not None:
        _validate_segment(agent_slug, field_name="agent_slug")
        directory = root / agent_slug
        if not directory.exists():
            return []
        return sorted(directory.glob("*.yaml"))
    return sorted(root.glob("*/*.yaml"))


def _validate_segment(value: str, *, field_name: str) -> None:
    if not _SEGMENT_PATTERN.fullmatch(value):
        raise JobStoreError(f"{field_name} must contain only letters, numbers, dashes, or underscores")


def _validate_record(record: JobRecord) -> JobRecord:
    if record.status not in JOB_STATUSES:
        raise JobStoreError(f"invalid job status: {record.status}")
    if not record.id:
        raise JobStoreError("job id cannot be empty")
    if not record.agent_slug:
        raise JobStoreError("job agent_slug cannot be empty")
    if not record.payload_type:
        raise JobStoreError("job payload_type cannot be empty")
    _validate_segment(record.agent_slug, field_name="agent_slug")
    _validate_segment(record.id, field_name="job_id")
    _validate_segment(record.payload_type, field_name="payload_type")
    return record
