from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .yaml_store import read_yaml, write_yaml


def memory_root(state_dir: Path) -> Path:
    return state_dir / "memory"


def memory_strategy_dir(state_dir: Path, agent_slug: str, strategy_slug: str) -> Path:
    return memory_root(state_dir) / agent_slug / strategy_slug


def list_memory_record_paths(state_dir: Path, agent_slug: str, strategy_slug: str) -> list[Path]:
    directory = memory_strategy_dir(state_dir, agent_slug, strategy_slug)
    if not directory.exists():
        return []
    return sorted(directory.glob("*.yaml"))


def load_memory_records(state_dir: Path, agent_slug: str, strategy_slug: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in list_memory_record_paths(state_dir, agent_slug, strategy_slug):
        data = read_yaml(path)
        if isinstance(data, dict):
            records.append(data)
    records.sort(key=_record_sort_key)
    return records


def write_memory_record(
    state_dir: Path,
    *,
    agent_slug: str,
    strategy_slug: str,
    trigger: str,
    turn: int,
    score: float,
    data: dict[str, Any],
    raw_output: str,
    embedded: bool = False,
    embedding_model: str | None = None,
    qdrant_collection: str | None = None,
    qdrant_point_id: str | None = None,
    memory_text: str | None = None,
) -> Path:
    timestamp = int(time.time())
    path = memory_strategy_dir(state_dir, agent_slug, strategy_slug) / f"{timestamp}_{turn}_{trigger}.yaml"
    record = {
        "agent_slug": agent_slug,
        "strategy_slug": strategy_slug,
        "trigger": trigger,
        "turn": turn,
        "created_at": timestamp,
        "score": score,
        "data": data,
        "raw_output": raw_output,
    }
    if embedded:
        record["embedded"] = True
    if embedding_model:
        record["embedding_model"] = embedding_model
    if qdrant_collection:
        record["qdrant_collection"] = qdrant_collection
    if qdrant_point_id:
        record["qdrant_point_id"] = qdrant_point_id
    if memory_text:
        record["memory_text"] = memory_text
    write_yaml(path, record)
    return path


def prune_memory_records(
    state_dir: Path,
    *,
    agent_slug: str,
    strategy_slug: str,
    max_items: int,
    max_ttl: int,
    prune_strategy: str,
) -> list[dict[str, Any]]:
    paths = list_memory_record_paths(state_dir, agent_slug, strategy_slug)
    if not paths:
        return []

    records: list[tuple[Path, dict[str, Any]]] = []
    now = int(time.time())
    for path in paths:
        data = read_yaml(path)
        if isinstance(data, dict):
            records.append((path, data))

    removed_records: list[dict[str, Any]] = []
    if max_ttl > 0:
        for path, data in list(records):
            created_at = int(data.get("created_at", 0))
            if created_at and now - created_at > max_ttl:
                path.unlink(missing_ok=True)
                records.remove((path, data))
                removed_records.append(data)

    if max_items > 0 and len(records) > max_items:
        if prune_strategy == "lowest_score":
            records.sort(key=lambda item: (_record_score(item[1]), int(item[1].get("created_at", 0))))
        else:
            records.sort(key=lambda item: int(item[1].get("created_at", 0)))
        excess = len(records) - max_items
        for path, data in records[:excess]:
            path.unlink(missing_ok=True)
            removed_records.append(data)
    return removed_records


def memory_stats(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {
            "count": 0,
            "latest_created_at": None,
            "latest_turn": None,
            "latest_score": None,
        }

    latest = max(records, key=_record_sort_key)
    return {
        "count": len(records),
        "latest_created_at": latest.get("created_at"),
        "latest_turn": latest.get("turn"),
        "latest_score": latest.get("score"),
    }


def _record_sort_key(record: dict[str, Any]) -> tuple[int, int]:
    return (int(record.get("created_at", 0)), int(record.get("turn", 0)))


def _record_score(record: dict[str, Any]) -> float:
    try:
        return float(record.get("score", 0.0))
    except (TypeError, ValueError):
        return 0.0
