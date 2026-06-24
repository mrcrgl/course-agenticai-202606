from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppSettings:
    api_base_url: str
    api_key: str
    brave_search_api_key: str
    model: str
    embedding_model: str
    qdrant_url: str
    agent_slug: str
    config_dir: Path
    state_dir: Path
    timeout_seconds: float
    skill_max_user_messages: int


def load_settings(*, agent_override: str | None = None, model_override: str | None = None) -> AppSettings:
    config_dir = Path(os.getenv("AGENTIC_CONFIG_DIR", "./config")).expanduser()
    state_dir = Path(os.getenv("AGENTIC_STATE_DIR", "./state")).expanduser()
    api_base_url = os.getenv("AGENTIC_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    api_key = os.getenv("AGENTIC_API_KEY", "")
    brave_search_api_key = os.getenv("BRAVE_SEARCH_API_KEY", "")
    model = (model_override or os.getenv("AGENTIC_MODEL", "")).strip()
    embedding_model = (os.getenv("AGENTIC_EMBEDDING_MODEL") or model).strip()
    qdrant_url = os.getenv("AGENTIC_QDRANT_URL", "http://localhost:6333").rstrip("/")
    agent_slug = (agent_override or "").strip()
    timeout_seconds = float(os.getenv("AGENTIC_TIMEOUT_SECONDS", "120"))
    skill_max_user_messages = int(os.getenv("AGENTIC_SKILL_MAX_USER_MESSAGES", "5"))

    return AppSettings(
        api_base_url=api_base_url,
        api_key=api_key,
        brave_search_api_key=brave_search_api_key,
        model=model,
        embedding_model=embedding_model,
        qdrant_url=qdrant_url,
        agent_slug=agent_slug,
        config_dir=config_dir,
        state_dir=state_dir,
        timeout_seconds=timeout_seconds,
        skill_max_user_messages=skill_max_user_messages,
    )
