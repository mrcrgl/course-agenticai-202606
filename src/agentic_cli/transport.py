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
    tools: list[dict[str, Any]] | None = None,
    timeout_seconds: float,
) -> dict[str, Any]:
    payload = _chat_completion_payload(model=model, messages=messages, stream=False, tools=tools)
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


def request_embeddings(
    *,
    api_base_url: str,
    api_key: str,
    model: str,
    input_text: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    payload = {
        "model": model,
        "input": input_text,
    }
    request = Request(
        _embeddings_url(api_base_url),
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
    tools: list[dict[str, Any]] | None = None,
    timeout_seconds: float,
) -> Iterator[str]:
    url = _chat_completions_url(api_base_url)
    payload = _chat_completion_payload(model=model, messages=messages, stream=True, tools=tools)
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


def stream_chat_completion_events(
    *,
    api_base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    tools: list[dict[str, Any]] | None = None,
    timeout_seconds: float,
) -> Iterator[dict[str, Any]]:
    url = _chat_completions_url(api_base_url)
    payload = _chat_completion_payload(model=model, messages=messages, stream=True, tools=tools)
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
                yield json.loads(data)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ChatTransportError(f"API request failed with HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise ChatTransportError(f"API request failed: {exc.reason}") from exc


def _chat_completion_payload(
    *, model: str, messages: list[dict[str, str]], stream: bool, tools: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    payload = {
        "model": model,
        "messages": messages,
        "stream": stream,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    return payload


def _chat_completions_url(api_base_url: str) -> str:
    base = api_base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return urljoin(base + "/", "chat/completions")


def _embeddings_url(api_base_url: str) -> str:
    base = api_base_url.rstrip("/")
    if base.endswith("/embeddings"):
        return base
    return urljoin(base + "/", "embeddings")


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
