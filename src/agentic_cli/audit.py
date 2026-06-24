from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from .yaml_store import write_yaml

_TURN_PATTERN = re.compile(r"^(?P<timestamp>\d+)_(?P<kind>req|res)_(?P<turn>\d+)\.yaml$")


def audit_dir(state_dir: Path) -> Path:
    return state_dir / "audit"


def next_turn_number(state_dir: Path) -> int:
    directory = audit_dir(state_dir)
    if not directory.exists():
        return 1

    highest = 0
    for path in directory.glob("*.yaml"):
        match = _TURN_PATTERN.match(path.name)
        if match:
            highest = max(highest, int(match.group("turn")))
    return highest + 1


def write_request_audit(state_dir: Path, turn: int, record: dict[str, Any]) -> Path:
    timestamp = int(time.time())
    path = audit_dir(state_dir) / f"{timestamp}_req_{turn}.yaml"
    write_yaml(path, record)
    return path


def write_response_audit(state_dir: Path, turn: int, record: dict[str, Any]) -> Path:
    timestamp = int(time.time())
    path = audit_dir(state_dir) / f"{timestamp}_res_{turn}.yaml"
    write_yaml(path, record)
    return path
