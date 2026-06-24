from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppSettings:
    api_base_url: str
    api_key: str
    model: str
    agent_slug: str
    config_dir: Path
    state_dir: Path
    timeout_seconds: float


def load_settings(*, agent_override: str | None = None, model_override: str | None = None) -> AppSettings:
    config_dir = Path(os.getenv("AGENTIC_CONFIG_DIR", "./config")).expanduser()
    state_dir = Path(os.getenv("AGENTIC_STATE_DIR", "./state")).expanduser()
    api_base_url = os.getenv("AGENTIC_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    api_key = os.getenv("AGENTIC_API_KEY", "")
    model = (model_override or os.getenv("AGENTIC_MODEL", "")).strip()
    agent_slug = (agent_override or "").strip()
    timeout_seconds = float(os.getenv("AGENTIC_TIMEOUT_SECONDS", "120"))

    return AppSettings(
        api_base_url=api_base_url,
        api_key=api_key,
        model=model,
        agent_slug=agent_slug,
        config_dir=config_dir,
        state_dir=state_dir,
        timeout_seconds=timeout_seconds,
    )
