from __future__ import annotations

import asyncio
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from .config_loader import list_mcp_integrations
from .config_models import MCPIntegrationProfile
from .tool_models import MCPServerStatus, ToolExecutionResult, ToolSummary


@dataclass(frozen=True, slots=True)
class MCPToolDefinition:
    integration_key: str
    integration_name: str
    name: str
    qualified_name: str
    openai_name: str
    description: str
    input_schema: dict[str, Any]


class MCPToolPortError(RuntimeError):
    pass


class MCPToolPort:
    def __init__(self, *, config_dir: Path, timeout_seconds: float) -> None:
        self.config_dir = config_dir
        self.timeout_seconds = timeout_seconds
        self._integrations = list_mcp_integrations(config_dir)
        self._tool_cache: dict[str, tuple[MCPToolDefinition, ...]] = {}
        self._status_cache: dict[str, MCPServerStatus] = {}

    def list_tools(self) -> tuple[ToolSummary, ...]:
        summaries: list[ToolSummary] = []
        for tool in self._discover_all_tools():
            summaries.append(
                ToolSummary(
                    name=tool.qualified_name,
                    description=f"{tool.description} [integration={tool.integration_key}, openai={tool.openai_name}]",
                    available=True,
                )
            )
        return tuple(summaries)

    def openai_tool_specs(self) -> list[dict[str, Any]]:
        specs: list[dict[str, Any]] = []
        for tool in self._discover_all_tools():
            specs.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.openai_name,
                        "description": f"{tool.description} [integration={tool.integration_key}, original={tool.qualified_name}]",
                        "parameters": tool.input_schema,
                    },
                }
            )
        return specs

    def server_statuses(self) -> tuple[MCPServerStatus, ...]:
        statuses: list[MCPServerStatus] = []
        for integration in self._integrations:
            statuses.append(self._status_for_integration(integration))
        return tuple(statuses)

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        tool = self.resolve_tool(tool_name)
        if tool is None:
            raise MCPToolPortError(f"unknown MCP tool: {tool_name}")

        integration = self._integration_by_key(tool.integration_key)
        if integration is None:
            raise MCPToolPortError(f"unknown MCP integration: {tool.integration_key}")

        return _run_async(
            _execute_mcp_tool(
                integration=integration,
                tool_name=tool.name,
                arguments=arguments,
                timeout_seconds=self.timeout_seconds,
            )
        )

    def _discover_all_tools(self) -> tuple[MCPToolDefinition, ...]:
        tools: list[MCPToolDefinition] = []
        for integration in self._integrations:
            tools.extend(self._discover_tools_for_integration(integration))
        return tuple(tools)

    def _discover_tools_for_integration(self, integration: MCPIntegrationProfile) -> tuple[MCPToolDefinition, ...]:
        cached = self._tool_cache.get(integration.key)
        if cached is not None:
            return cached
        discovered, status = self._discover_integration_tools_and_status(integration)
        self._tool_cache[integration.key] = discovered
        self._status_cache[integration.key] = status
        return discovered

    def _refresh_cache_for(self, integration: MCPIntegrationProfile) -> None:
        self._tool_cache.pop(integration.key, None)
        self._status_cache.pop(integration.key, None)
        self._discover_tools_for_integration(integration)

    def _status_for_integration(self, integration: MCPIntegrationProfile) -> MCPServerStatus:
        cached = self._status_cache.get(integration.key)
        if cached is not None:
            return cached
        _, status = self._discover_integration_tools_and_status(integration)
        self._status_cache[integration.key] = status
        return status

    def _discover_integration_tools_and_status(
        self, integration: MCPIntegrationProfile
    ) -> tuple[tuple[MCPToolDefinition, ...], MCPServerStatus]:
        try:
            discovered = _run_async(_list_mcp_tools(integration, timeout_seconds=self.timeout_seconds))
            status = MCPServerStatus(
                key=integration.key,
                name=integration.name,
                url=integration.url,
                reachable=True,
                tool_count=len(discovered),
            )
            return discovered, status
        except MCPToolPortError as exc:
            print(f"MCP discovery failed for {integration.key}: {exc}")
            status = MCPServerStatus(
                key=integration.key,
                name=integration.name,
                url=integration.url,
                reachable=False,
                tool_count=0,
                error=str(exc),
            )
            return (), status

    def _tool_by_qualified_name(self, tool_name: str) -> MCPToolDefinition | None:
        for tool in self._tool_cache.values():
            for definition in tool:
                if definition.qualified_name == tool_name:
                    return definition
        return None

    def _tool_by_openai_name(self, tool_name: str) -> MCPToolDefinition | None:
        for tool in self._tool_cache.values():
            for definition in tool:
                if definition.openai_name == tool_name:
                    return definition
        return None

    def resolve_tool(self, tool_name: str) -> MCPToolDefinition | None:
        tool = self._tool_by_openai_name(tool_name) or self._tool_by_qualified_name(tool_name)
        if tool is not None:
            return tool

        integration_key, _ = _split_qualified_tool_name(tool_name)
        if integration_key is None:
            return None
        integration = self._integration_by_key(integration_key)
        if integration is None:
            return None
        self._refresh_cache_for(integration)
        return self._tool_by_openai_name(tool_name) or self._tool_by_qualified_name(tool_name)

    def _integration_by_key(self, key: str) -> MCPIntegrationProfile | None:
        for integration in self._integrations:
            if integration.key == key:
                return integration
        return None


async def _list_mcp_tools(
    integration: MCPIntegrationProfile,
    *,
    timeout_seconds: float,
) -> tuple[MCPToolDefinition, ...]:
    client_session_cls, streamable_http_client = _load_mcp_sdk()
    headers = _expanded_headers(integration.headers)
    async with httpx.AsyncClient(
        headers=headers,
        follow_redirects=True,
        timeout=timeout_seconds,
    ) as http_client:
        async with streamable_http_client(integration.url, http_client=http_client) as (
            read_stream,
            write_stream,
            _,
        ):
            async with client_session_cls(read_stream, write_stream) as session:
                await session.initialize()
                response = await session.list_tools()
                tools: list[MCPToolDefinition] = []
                for tool in response.tools:
                    tool_dict = _as_dict(tool)
                    name = str(tool_dict.get("name", "")).strip()
                    if not name:
                        continue
                    qualified_name = f"{integration.key}.{name}"
                    openai_name = _safe_openai_name(integration.key, name)
                    description = str(tool_dict.get("description", "")).strip()
                    input_schema = tool_dict.get("inputSchema") or tool_dict.get("input_schema") or {}
                    if not isinstance(input_schema, dict):
                        input_schema = {}
                    tools.append(
                        MCPToolDefinition(
                            integration_key=integration.key,
                            integration_name=integration.name,
                            name=name,
                            qualified_name=qualified_name,
                            openai_name=openai_name,
                            description=description,
                            input_schema=input_schema,
                        )
                    )
                return tuple(tools)


async def _execute_mcp_tool(
    *,
    integration: MCPIntegrationProfile,
    tool_name: str,
    arguments: dict[str, Any],
    timeout_seconds: float,
) -> ToolExecutionResult:
    client_session_cls, streamable_http_client = _load_mcp_sdk()
    headers = _expanded_headers(integration.headers)
    async with httpx.AsyncClient(
        headers=headers,
        follow_redirects=True,
        timeout=timeout_seconds,
    ) as http_client:
        async with streamable_http_client(integration.url, http_client=http_client) as (
            read_stream,
            write_stream,
            _,
        ):
            async with client_session_cls(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)
                if getattr(result, "isError", False):
                    raise MCPToolPortError(_render_tool_result(result) or f"MCP tool {tool_name} failed")
                content = _render_tool_result(result)
                metadata = _as_dict(result)
                return ToolExecutionResult(content=content, metadata=metadata)


def _render_tool_result(result: Any) -> str:
    structured = getattr(result, "structuredContent", None)
    if structured:
        return _yaml_dump(_as_dict(structured) if not isinstance(structured, dict) else structured)

    content_blocks = getattr(result, "content", []) or []
    text_chunks: list[str] = []
    for block in content_blocks:
        if hasattr(block, "text"):
            text_chunks.append(str(getattr(block, "text")))
        elif isinstance(block, dict) and "text" in block:
            text_chunks.append(str(block["text"]))
        else:
            text_chunks.append(_yaml_dump(_as_dict(block)))
    if text_chunks:
        return "\n".join(chunk for chunk in text_chunks if chunk).strip()
    return _yaml_dump(_as_dict(result))


def _split_qualified_tool_name(tool_name: str) -> tuple[str | None, str]:
    if "." not in tool_name:
        return None, tool_name
    integration_key, raw_name = tool_name.split(".", 1)
    return integration_key.strip() or None, raw_name.strip()


def _safe_openai_name(integration_key: str, tool_name: str) -> str:
    raw = f"{integration_key}__{tool_name}"
    return re.sub(r"[^a-zA-Z0-9_-]", "_", raw)


def _expanded_headers(headers: tuple[tuple[str, str], ...]) -> dict[str, str]:
    expanded: dict[str, str] = {}
    for name, value in headers:
        expanded[name] = _expand_env_vars(value)
    return expanded


_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand_env_vars(value: str) -> str:
    def repl(match: re.Match[str]) -> str:
        env_name = match.group(1)
        if env_name not in os.environ:
            raise MCPToolPortError(f"missing environment variable for MCP header: {env_name}")
        return os.environ[env_name]

    return _ENV_PATTERN.sub(repl, value)


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        dumped = value.model_dump()
        if isinstance(dumped, dict):
            return dumped
    if hasattr(value, "__dict__"):
        data = {
            key: nested
            for key, nested in vars(value).items()
            if not key.startswith("_")
        }
        return data
    return {}


def _yaml_dump(data: dict[str, Any]) -> str:
    import yaml

    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True).strip()


def _run_async(coro: Any) -> Any:
    return asyncio.run(coro)


def _load_mcp_sdk():
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
    except ImportError as exc:
        raise MCPToolPortError(
            "MCP support requires the 'mcp' package. Install the project requirements first."
        ) from exc
    return ClientSession, streamable_http_client
