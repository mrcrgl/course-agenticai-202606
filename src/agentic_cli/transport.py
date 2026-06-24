from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


class ChatTransportError(RuntimeError):
    pass


def request_chat_completion(
    *,
    api_base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    timeout_seconds: float,
) -> dict[str, Any]:
    payload = _chat_completion_payload(model=model, messages=messages, stream=False)
    request = Request(
        _chat_completions_url(api_base_url),
        data=json.dumps(payload).encode("utf-8"),
        headers=_headers(api_key, stream=False),
        method="POST",
    )

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ChatTransportError(f"API request failed with HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise ChatTransportError(f"API request failed: {exc.reason}") from exc


def stream_chat_completion(
    *,
    api_base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    timeout_seconds: float,
) -> Iterator[str]:
    url = _chat_completions_url(api_base_url)
    payload = _chat_completion_payload(model=model, messages=messages, stream=True)
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=_headers(api_key, stream=True),
        method="POST",
    )

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            for raw_line in iter(response.readline, b""):
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if data == "[DONE]":
                    break
                event = json.loads(data)
                yield from _extract_deltas(event)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ChatTransportError(f"API request failed with HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise ChatTransportError(f"API request failed: {exc.reason}") from exc


def _chat_completion_payload(*, model: str, messages: list[dict[str, str]], stream: bool) -> dict[str, Any]:
    return {
        "model": model,
        "messages": messages,
        "stream": stream,
    }


def _chat_completions_url(api_base_url: str) -> str:
    base = api_base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return urljoin(base + "/", "chat/completions")


def _headers(api_key: str, *, stream: bool) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _extract_deltas(event: dict[str, Any]) -> Iterator[str]:
    choices = event.get("choices") or []
    for choice in choices:
        delta = choice.get("delta") or {}
        content = delta.get("content")
        if content:
            yield str(content)
