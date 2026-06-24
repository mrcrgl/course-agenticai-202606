from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(search_root: Path | None = None) -> None:
    root = search_root or Path.cwd()
    dotenv_path = _find_dotenv(root)
    if dotenv_path is None:
        return

    for key, value in _parse_dotenv(dotenv_path).items():
        os.environ.setdefault(key, value)


def _find_dotenv(start: Path) -> Path | None:
    current = start.resolve()
    while True:
        candidate = current / ".env"
        if candidate.exists():
            return candidate
        if current.parent == current:
            return None
        current = current.parent


def _parse_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = _unquote(value.strip())
    return values


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value
