from __future__ import annotations

import time
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

from .yaml_store import read_yaml, write_yaml


class DocumentStoreError(RuntimeError):
    pass


_DOCUMENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def documents_root(state_dir: Path) -> Path:
    return state_dir / "documents"


def document_path(state_dir: Path, document_id: str) -> Path:
    _validate_document_id(document_id)
    return documents_root(state_dir) / f"{document_id}.yaml"


def create_document(
    state_dir: Path,
    *,
    name: str,
    content: str,
    content_type: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    document_id = uuid4().hex
    timestamp = int(time.time())
    record = {
        "id": document_id,
        "name": name,
        "content_type": content_type,
        "content_length": len(content.encode("utf-8")),
        "created_at": timestamp,
        "updated_at": timestamp,
        "metadata": metadata or {},
        "content": content,
    }
    write_yaml(document_path(state_dir, document_id), record)
    return record


def read_document(state_dir: Path, document_id: str) -> dict[str, Any]:
    path = document_path(state_dir, document_id)
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise DocumentStoreError(f"document {document_id} must contain a mapping")
    return data


def update_document(
    state_dir: Path,
    *,
    document_id: str,
    name: str | None = None,
    content: str | None = None,
    content_type: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    record = read_document(state_dir, document_id)
    if name is not None:
        record["name"] = name
    if content is not None:
        record["content"] = content
        record["content_length"] = len(content.encode("utf-8"))
    if content_type is not None:
        record["content_type"] = content_type
    if metadata is not None:
        existing = record.get("metadata")
        if not isinstance(existing, dict):
            existing = {}
        existing.update(metadata)
        record["metadata"] = existing
    record["updated_at"] = int(time.time())
    write_yaml(document_path(state_dir, document_id), record)
    return record


def list_documents(state_dir: Path) -> list[dict[str, Any]]:
    root = documents_root(state_dir)
    if not root.exists():
        return []
    records: list[dict[str, Any]] = []
    for path in sorted(root.glob("*.yaml")):
        data = read_yaml(path)
        if isinstance(data, dict):
            records.append(
                {
                    "id": data.get("id"),
                    "name": data.get("name"),
                    "content_type": data.get("content_type"),
                    "content_length": data.get("content_length"),
                    "created_at": data.get("created_at"),
                    "updated_at": data.get("updated_at"),
                    "metadata": data.get("metadata", {}),
                }
            )
    records.sort(key=lambda record: (int(record.get("created_at", 0)), str(record.get("name", ""))))
    return records


def _validate_document_id(document_id: str) -> None:
    if not _DOCUMENT_ID_PATTERN.fullmatch(document_id):
        raise DocumentStoreError(f"invalid document id: {document_id}")
