from __future__ import annotations

from typing import Any

from .transport import ChatTransportError, request_embeddings


def fetch_embedding(*, api_base_url: str, api_key: str, model: str, text: str, timeout_seconds: float) -> list[float]:
    response = request_embeddings(
        api_base_url=api_base_url,
        api_key=api_key,
        model=model,
        input_text=text,
        timeout_seconds=timeout_seconds,
    )
    return _extract_embedding(response)


def _extract_embedding(response: dict[str, Any]) -> list[float]:
    data = response.get("data") or []
    if not data:
        raise ChatTransportError("embeddings response did not contain data")
    embedding = data[0].get("embedding")
    if not isinstance(embedding, list):
        raise ChatTransportError("embeddings response did not contain an embedding vector")
    try:
        return [float(value) for value in embedding]
    except (TypeError, ValueError) as exc:
        raise ChatTransportError("embeddings response contained invalid embedding values") from exc
