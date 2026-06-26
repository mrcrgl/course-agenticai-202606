from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .scorecard_models import ScorecardResult
from .yaml_store import read_yaml, write_yaml


class ScorecardStoreError(RuntimeError):
    pass


_SEGMENT_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def scorecards_root(state_dir: Path) -> Path:
    return state_dir / "scorecards"


def write_scorecard_result(state_dir: Path, result: ScorecardResult) -> Path:
    _validate_segment(result.agent_slug, field_name="agent_slug")
    _validate_segment(result.scorecard_slug, field_name="scorecard_slug")
    filename = f"{result.timestamp}_{result.turn}_{result.scorecard_slug}.yaml"
    path = scorecards_root(state_dir) / result.agent_slug / result.scorecard_slug / filename
    write_yaml(path, result.to_dict())
    return path


def list_scorecard_results(
    state_dir: Path,
    *,
    agent_slug: str | None = None,
    scorecard_slug: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    paths = _scorecard_paths(
        state_dir,
        agent_slug=agent_slug,
        scorecard_slug=scorecard_slug,
    )
    rows: list[dict[str, Any]] = []
    for path in paths:
        data = read_yaml(path)
        if isinstance(data, dict):
            rows.append(data)
    rows.sort(key=lambda row: (int(row.get("timestamp", 0)), int(row.get("turn", 0))))
    if limit is not None and limit >= 0:
        return rows[-limit:]
    return rows


def _scorecard_paths(
    state_dir: Path,
    *,
    agent_slug: str | None,
    scorecard_slug: str | None,
) -> list[Path]:
    root = scorecards_root(state_dir)
    if not root.exists():
        return []
    if agent_slug is not None:
        _validate_segment(agent_slug, field_name="agent_slug")
    if scorecard_slug is not None:
        _validate_segment(scorecard_slug, field_name="scorecard_slug")

    if agent_slug and scorecard_slug:
        return sorted((root / agent_slug / scorecard_slug).glob("*.yaml"))
    if agent_slug:
        return sorted((root / agent_slug).glob("*/*.yaml"))
    if scorecard_slug:
        return sorted(root.glob(f"*/{scorecard_slug}/*.yaml"))
    return sorted(root.glob("*/*/*.yaml"))


def _validate_segment(value: str, *, field_name: str) -> None:
    if not _SEGMENT_PATTERN.fullmatch(value):
        raise ScorecardStoreError(
            f"{field_name} must contain only letters, numbers, dashes, or underscores"
        )
