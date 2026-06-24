from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from ..document_store import create_document, list_documents, read_document, update_document


def build_documents_server(
    *,
    state_dir: Path,
    host: str = "127.0.0.1",
    port: int = 8001,
    streamable_http_path: str = "/mcp",
) -> FastMCP:
    server = FastMCP(
        name="documents",
        host=host,
        port=port,
        streamable_http_path=_normalize_path(streamable_http_path),
    )

    @server.tool(name="document_create", description="Create a YAML document in state/documents.")
    def document_create(
        name: str,
        content: str,
        content_type: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return _create_document(state_dir, name=name, content=content, content_type=content_type, metadata=metadata)

    @server.tool(name="document_read", description="Read a YAML document from state/documents by id.")
    def document_read(document_id: str) -> dict[str, Any]:
        return read_document(state_dir, document_id.strip())

    @server.tool(name="document_update", description="Update a YAML document stored in state/documents.")
    def document_update(
        document_id: str,
        name: str | None = None,
        content: str | None = None,
        content_type: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return update_document(
            state_dir,
            document_id=document_id.strip(),
            name=_optional_str(name),
            content=_optional_str(content),
            content_type=_optional_str(content_type),
            metadata=metadata,
        )

    @server.tool(name="document_list", description="List documents stored in state/documents.")
    def document_list() -> dict[str, Any]:
        return {"documents": list_documents(state_dir)}

    return server


def _create_document(
    state_dir: Path,
    *,
    name: str,
    content: str,
    content_type: str,
    metadata: dict[str, Any] | None,
) -> dict[str, Any]:
    if metadata is not None and not isinstance(metadata, dict):
        raise ValueError("document metadata must be an object")
    return create_document(
        state_dir,
        name=name.strip(),
        content=content,
        content_type=content_type.strip(),
        metadata=metadata,
    )


def _optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


def _normalize_path(value: str) -> str:
    path = value.strip() or "/mcp"
    if not path.startswith("/"):
        path = f"/{path}"
    return path
