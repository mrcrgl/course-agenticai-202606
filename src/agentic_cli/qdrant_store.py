from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


class QdrantStoreError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class QdrantPoint:
    id: str
    score: float
    payload: dict[str, Any]


def ensure_collection(*, base_url: str, api_key: str, collection_name: str, vector_size: int, timeout_seconds: float) -> None:
    try:
        _request_json(
            "GET",
            _collection_url(base_url, collection_name),
            api_key=api_key,
            payload=None,
            timeout_seconds=timeout_seconds,
        )
        return
    except QdrantStoreError as exc:
        if "http 404" not in str(exc).lower():
            raise

    _request_json(
        "PUT",
        _collection_url(base_url, collection_name),
        api_key=api_key,
        payload={"vectors": {"size": vector_size, "distance": "Cosine"}},
        timeout_seconds=timeout_seconds,
    )


def upsert_point(
    *,
    base_url: str,
    api_key: str,
    collection_name: str,
    vector: list[float],
    payload: dict[str, Any],
    timeout_seconds: float,
    point_id: str | None = None,
) -> str:
    point_id = point_id or str(uuid4())
    _request_json(
        "PUT",
        _points_url(base_url, collection_name, query={"wait": "true"}),
        api_key=api_key,
        payload={
            "points": [
                {
                    "id": point_id,
                    "vector": vector,
                    "payload": payload,
                }
            ]
        },
        timeout_seconds=timeout_seconds,
    )
    return point_id


def delete_points(
    *,
    base_url: str,
    api_key: str,
    collection_name: str,
    point_ids: list[str],
    timeout_seconds: float,
) -> None:
    if not point_ids:
        return
    _request_json(
        "POST",
        _delete_points_url(base_url, collection_name, query={"wait": "true"}),
        api_key=api_key,
        payload={"points": point_ids},
        timeout_seconds=timeout_seconds,
    )


def search_points(
    *,
    base_url: str,
    api_key: str,
    collection_name: str,
    vector: list[float],
    timeout_seconds: float,
    top_k: int,
    score_threshold: float,
    filter_: dict[str, Any] | None = None,
) -> list[QdrantPoint]:
    data = _request_json(
        "POST",
        _search_url(base_url, collection_name),
        api_key=api_key,
        payload={
            "vector": vector,
            "limit": top_k,
            "score_threshold": score_threshold,
            "with_payload": True,
            "with_vector": False,
            "filter": filter_ or {},
        },
        timeout_seconds=timeout_seconds,
    )
    result = []
    for item in data.get("result") or []:
        payload = item.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        result.append(
            QdrantPoint(
                id=str(item.get("id", "")),
                score=float(item.get("score", 0.0) or 0.0),
                payload=payload,
            )
        )
    return result


def _request_json(
    method: str,
    url: str,
    *,
    api_key: str,
    payload: dict[str, Any] | None,
    timeout_seconds: float,
) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    request.add_header("Accept", "application/json")
    if api_key:
        request.add_header("Authorization", f"Bearer {api_key}")

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            text = response.read().decode("utf-8")
            return json.loads(text) if text.strip() else {}
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise QdrantStoreError(f"Qdrant request failed with HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise QdrantStoreError(f"Qdrant request failed: {exc.reason}") from exc


def _collection_url(base_url: str, collection_name: str) -> str:
    return urljoin(base_url.rstrip("/") + "/", f"collections/{collection_name}")


def _points_url(base_url: str, collection_name: str, *, query: dict[str, str] | None = None) -> str:
    url = urljoin(base_url.rstrip("/") + "/", f"collections/{collection_name}/points")
    if not query:
        return url
    return f"{url}?{urlencode(query)}"


def _search_url(base_url: str, collection_name: str) -> str:
    return urljoin(base_url.rstrip("/") + "/", f"collections/{collection_name}/points/search")


def _delete_points_url(base_url: str, collection_name: str, *, query: dict[str, str] | None = None) -> str:
    url = urljoin(base_url.rstrip("/") + "/", f"collections/{collection_name}/points/delete")
    if not query:
        return url
    return f"{url}?{urlencode(query)}"
