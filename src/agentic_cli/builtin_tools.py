from __future__ import annotations

import re
import os
import subprocess
import time
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .document_store import create_document
from .job_tools import job_tool_definitions
from .task_tools import task_tool_definitions
from .tool_definitions import BuiltinToolDefinition
from .config_models import AgentProfile
from .skills_service import SkillService, SkillServiceError
from .tool_models import ToolExecutionResult, ToolSummary


def builtin_tool_definitions() -> tuple[BuiltinToolDefinition, ...]:
    return (
        BuiltinToolDefinition(
            name="get_datetime",
            description="Return the current date and time in ISO-8601 format.",
            parameters={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=_tool_get_datetime,
        ),
        BuiltinToolDefinition(
            name="web_fetch",
            description="Fetch a URL and optionally store the result as a document.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "store_as_document": {"type": "boolean"},
                    "document_name": {"type": "string"},
                    "convert_html_to_markdown": {"type": "boolean"},
                },
                "required": ["url"],
                "additionalProperties": False,
            },
            handler=_tool_web_fetch,
        ),
        BuiltinToolDefinition(
            name="skill_activate",
            description="Activate a discovered skill and inject its full instructions into the system prompt.",
            parameters={
                "type": "object",
                "properties": {
                    "skill_name": {"type": "string"},
                },
                "required": ["skill_name"],
                "additionalProperties": False,
            },
            handler=_tool_skill_activate,
        ),
        BuiltinToolDefinition(
            name="skill_offload",
            description="Offload an active skill from the system prompt.",
            parameters={
                "type": "object",
                "properties": {
                    "skill_name": {"type": "string"},
                },
                "required": ["skill_name"],
                "additionalProperties": False,
            },
            handler=_tool_skill_offload,
        ),
        BuiltinToolDefinition(
            name="run_container_shell",
            description=(
                "Use this for local filesystem inspection, file creation/update, and code execution "
                "inside a disposable Docker container. The project root is mounted by default; "
                "whitelisted folders can be mounted with mount_dir."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "mount_dir": {"type": "string"},
                },
                "required": ["command"],
                "additionalProperties": False,
            },
            handler=_tool_run_container_shell,
        ),
        BuiltinToolDefinition(
            name="web_search",
            description="Search the web with the Brave Search API.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "count": {"type": "integer", "minimum": 1, "maximum": 20},
                    "offset": {"type": "integer", "minimum": 0, "maximum": 9},
                    "freshness": {
                        "type": "string",
                        "description": "Brave freshness token such as pd, pw, pm, py, or a date range like 2022-04-01to2022-07-30.",
                    },
                    "country": {
                        "type": "string",
                        "pattern": "^[A-Za-z]{2}$",
                    },
                    "search_lang": {
                        "type": "string",
                        "pattern": "^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*$",
                    },
                    "ui_lang": {
                        "type": "string",
                        "pattern": "^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*$",
                    },
                    "safesearch": {
                        "type": "string",
                        "enum": ["off", "moderate", "strict"],
                    },
                    "extra_snippets": {"type": "boolean"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
            handler=_tool_web_search,
        ),
        *job_tool_definitions(),
        *task_tool_definitions(),
    )


def builtin_tool_summaries(agent_policies: tuple[str, ...]) -> tuple[ToolSummary, ...]:
    summaries: list[ToolSummary] = []
    for tool in builtin_tool_definitions():
        summaries.append(
            ToolSummary(
                name=tool.name,
                description=tool.description,
                available=_tool_enabled(tool.name, agent_policies),
            )
        )
    return tuple(summaries)


def builtin_tool_specs(agent_policies: tuple[str, ...]) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    for tool in builtin_tool_definitions():
        if not _tool_enabled(tool.name, agent_policies):
            continue
        specs.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
        )
    return specs


def execute_builtin_tool(
    *,
    state_dir: Path,
    agent: AgentProfile | None,
    tool_name: str,
    arguments: dict[str, Any],
    skill_service: SkillService | None = None,
) -> ToolExecutionResult:
    tool = _builtin_tool_map().get(tool_name)
    if tool is None:
        raise ValueError(f"unknown builtin tool: {tool_name}")
    return tool.handler(state_dir, agent, arguments, skill_service)


def _builtin_tool_map() -> dict[str, BuiltinToolDefinition]:
    return {tool.name: tool for tool in builtin_tool_definitions()}


def _tool_enabled(tool_name: str, policies: tuple[str, ...]) -> bool:
    if not policies:
        return False
    return any(tool_name == policy or tool_name.startswith(policy) for policy in policies)


def _tool_get_datetime(
    _: Path,
    __: AgentProfile | None,
    ___: dict[str, Any],
    ____: SkillService | None = None,
) -> ToolExecutionResult:
    now = time.time()
    current = datetime.now().astimezone().isoformat(timespec="seconds")
    return ToolExecutionResult(
        content=f"datetime: {current}\nunix_timestamp: {int(now)}",
        metadata={"kind": "datetime"},
    )


def _tool_web_fetch(
    state_dir: Path,
    _: AgentProfile | None,
    arguments: dict[str, Any],
    __: SkillService | None = None,
) -> ToolExecutionResult:
    url = str(arguments["url"]).strip()
    store_as_document = bool(arguments.get("store_as_document", False))
    convert_html = bool(arguments.get("convert_html_to_markdown", True))
    document_name = _optional_str(arguments.get("document_name")) or _default_document_name(url)
    try:
        response = _fetch_url(url)
        content_type = response["content_type"]
        body_text = response["content"]
        if convert_html and "html" in content_type.lower():
            body_text = _html_to_markdown(body_text)
            content_type = "text/markdown"

        payload: dict[str, Any] = {
            "url": url,
            "content_type": content_type,
            "content_length": len(body_text.encode("utf-8")),
            "stored_as_document": False,
            "success": True,
        }
        if store_as_document:
            record = create_document(
                state_dir,
                name=document_name,
                content=body_text,
                content_type=content_type,
                metadata={
                    "source_url": url,
                    "fetched_at": int(time.time()),
                    "response_status": response["status_code"],
                    "response_url": response["final_url"],
                },
            )
            payload.update(
                {
                    "stored_as_document": True,
                    "document_id": record["id"],
                    "document_name": record["name"],
                }
            )
        else:
            payload["content"] = body_text
        return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)
    except (RuntimeError, ValueError) as exc:
        payload = {
            "url": url,
            "stored_as_document": False,
            "success": False,
            "error": str(exc),
        }
        return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)


def _tool_skill_activate(
    _: Path,
    __: AgentProfile | None,
    arguments: dict[str, Any],
    skill_service: SkillService | None = None,
) -> ToolExecutionResult:
    if skill_service is None:
        raise RuntimeError("skill activation requires a skill service")
    skill_name = str(arguments["skill_name"]).strip()
    try:
        result = skill_service.activate(skill_name)
    except SkillServiceError as exc:
        raise RuntimeError(str(exc)) from exc
    payload = {
        "skill": result.name,
        "status": result.status,
        "description": result.description,
        "scope": result.scope,
        "location": result.location,
        "user_messages_seen": result.user_messages_seen,
        "user_messages_remaining": result.user_messages_remaining,
    }
    return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)


def _tool_skill_offload(
    _: Path,
    __: AgentProfile | None,
    arguments: dict[str, Any],
    skill_service: SkillService | None = None,
) -> ToolExecutionResult:
    if skill_service is None:
        raise RuntimeError("skill offload requires a skill service")
    skill_name = str(arguments["skill_name"]).strip()
    try:
        result = skill_service.offload(skill_name)
    except SkillServiceError as exc:
        raise RuntimeError(str(exc)) from exc
    payload = {
        "skill": result.name,
        "status": result.status,
        "description": result.description,
        "scope": result.scope,
        "location": result.location,
        "user_messages_seen": result.user_messages_seen,
        "user_messages_remaining": result.user_messages_remaining,
    }
    return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)


def _tool_run_container_shell(
    _: Path,
    __: AgentProfile | None,
    arguments: dict[str, Any],
    ___: SkillService | None = None,
) -> ToolExecutionResult:
    command = str(arguments["command"]).strip()
    if not command:
        raise RuntimeError("command cannot be empty")

    mount_dir_raw = _optional_str(arguments.get("mount_dir"))
    mount_dir = _resolve_mount_dir(mount_dir_raw) if mount_dir_raw else None
    image = "python:3.13-slim"
    container_workdir = "/workspace" if mount_dir is not None else "/tmp"
    docker_command = [
        "docker",
        "run",
        "--rm",
    ]
    if mount_dir is not None:
        docker_command.extend(
            [
                "-v",
                f"{mount_dir}:/workspace",
            ]
        )
    docker_command.extend(
        [
            "-w",
            container_workdir,
            image,
            "sh",
            "-lc",
            command,
        ]
    )

    try:
        completed = subprocess.run(
            docker_command,
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("docker is not available on this system") from exc

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    success = completed.returncode == 0
    payload: dict[str, Any] = {
        "command": command,
        "image": image,
        "mount_dir": str(mount_dir) if mount_dir is not None else None,
        "container_workdir": container_workdir,
        "exit_code": completed.returncode,
        "success": success,
        "removed": True,
    }
    if stdout:
        payload["stdout"] = stdout
    if stderr:
        payload["stderr"] = stderr
    content = _yaml_payload(payload)
    return ToolExecutionResult(content=content, metadata=payload)


def _tool_web_search(
    _: Path,
    __: AgentProfile | None,
    arguments: dict[str, Any],
    skill_service: SkillService | None = None,
) -> ToolExecutionResult:
    del skill_service
    query = str(arguments["query"]).strip()
    if not query:
        raise RuntimeError("query cannot be empty")

    api_key = _brave_search_api_key()
    if not api_key:
        payload = {
            "query": query,
            "success": False,
            "error": "BRAVE_SEARCH_API_KEY is not configured",
            "results": [],
        }
        return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)

    params = _build_brave_search_params(arguments, query)
    response = _perform_brave_search_request(api_key, params)
    if response.status_code == 422 and len(params) > 1:
        fallback_params = {"q": query}
        fallback_response = _perform_brave_search_request(api_key, fallback_params)
        if fallback_response.status_code < 400:
            response = fallback_response
            params = fallback_params
    if response.status_code >= 400:
        payload = {
            "query": query,
            "success": False,
            "http_status": response.status_code,
            "request_params": params,
            "error": _best_effort_response_error(response),
            "results": [],
        }
        return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)

    try:
        data = response.json()
    except ValueError:
        payload = {
            "query": query,
            "success": False,
            "http_status": response.status_code,
            "request_params": params,
            "error": "Brave search returned invalid JSON",
            "results": [],
        }
        return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)

    query_meta = data.get("query", {})
    web = data.get("web", {})
    results = web.get("results", [])
    payload_results: list[dict[str, Any]] = []
    if isinstance(results, list):
        for item in results[:20]:
            if not isinstance(item, dict):
                continue
            payload_results.append(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "description": item.get("description"),
                    "age": item.get("age"),
                    "favicon": item.get("profile", {}).get("url") if isinstance(item.get("profile"), dict) else None,
                    "extra_snippets": item.get("extra_snippets"),
                }
            )

    payload: dict[str, Any] = {
        "query": query_meta.get("original", query) if isinstance(query_meta, dict) else query,
        "success": True,
        "more_results_available": query_meta.get("more_results_available") if isinstance(query_meta, dict) else None,
        "results": payload_results,
    }
    if isinstance(web, dict):
        payload["total"] = web.get("total")
    return ToolExecutionResult(content=_yaml_payload(payload), metadata=payload)


def _fetch_url(url: str) -> dict[str, Any]:
    request = Request(
        url,
        headers={
            "User-Agent": "agentic-cli/1.0",
            "Accept": "text/html,application/json,text/plain,*/*",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read()
            content_type = response.headers.get_content_type()
            charset = response.headers.get_content_charset() or "utf-8"
            text = raw.decode(charset, errors="replace")
            return {
                "status_code": response.status,
                "final_url": response.geturl(),
                "content_type": content_type,
                "content": text,
            }
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"web fetch failed with HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"web fetch failed: {exc.reason}") from exc


def _yaml_payload(data: dict[str, Any]) -> str:
    import yaml

    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True).strip()


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _resolve_mount_dir(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    path = path.resolve()
    if not path.exists():
        raise RuntimeError(f"mount_dir does not exist: {path}")
    if not path.is_dir():
        raise RuntimeError(f"mount_dir must be a directory: {path}")
    return path


def _brave_search_api_key() -> str:
    return os.getenv("BRAVE_SEARCH_API_KEY", "").strip()


def _build_brave_search_params(arguments: dict[str, Any], query: str) -> dict[str, Any]:
    params: dict[str, Any] = {"q": query}

    count = _coerce_int(arguments.get("count"), minimum=1, maximum=20)
    if count is not None:
        params["count"] = count

    offset = _coerce_int(arguments.get("offset"), minimum=0, maximum=9)
    if offset is not None:
        params["offset"] = offset

    freshness = _optional_str(arguments.get("freshness"))
    if freshness and _is_valid_brave_freshness(freshness):
        params["freshness"] = freshness

    country = _optional_str(arguments.get("country"))
    if country and re.fullmatch(r"[A-Za-z]{2}", country):
        params["country"] = country.upper()

    search_lang = _optional_str(arguments.get("search_lang"))
    if search_lang and _is_valid_brave_language_tag(search_lang):
        params["search_lang"] = search_lang

    ui_lang = _optional_str(arguments.get("ui_lang"))
    if ui_lang and _is_valid_brave_language_tag(ui_lang):
        params["ui_lang"] = ui_lang

    safesearch = _optional_str(arguments.get("safesearch"))
    if safesearch in {"off", "moderate", "strict"}:
        params["safesearch"] = safesearch

    if bool(arguments.get("extra_snippets")):
        params["extra_snippets"] = "true"

    return params


def _perform_brave_search_request(api_key: str, params: dict[str, Any]):
    with _httpx_client() as client:
        return client.get(
            "https://api.search.brave.com/res/v1/web/search",
            params=params,
            headers={"X-Subscription-Token": api_key},
        )


def _best_effort_response_error(response: Any) -> str:
    text = getattr(response, "text", "")
    if not text:
        return f"HTTP {getattr(response, 'status_code', 'unknown')}"
    return f"HTTP {response.status_code}: {text}"


def _coerce_int(value: Any, *, minimum: int, maximum: int) -> int | None:
    if value is None:
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if number < minimum:
        return minimum
    if number > maximum:
        return maximum
    return number


def _is_valid_brave_freshness(value: str) -> bool:
    if value in {"pd", "pw", "pm", "py"}:
        return True
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}to\d{4}-\d{2}-\d{2}", value))


def _is_valid_brave_language_tag(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*", value))


def _httpx_client():
    import httpx

    return httpx.Client(timeout=30.0, follow_redirects=True)


def _default_document_name(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "document"
    leaf = path.rsplit("/", 1)[-1] or "document"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", leaf)[:120]


class _MarkdownHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._link_href: str | None = None
        self._list_level = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = dict(attrs)
        if tag in {"p", "div", "section"}:
            self.parts.append("\n\n")
        elif tag in {"br"}:
            self.parts.append("\n")
        elif tag in {"h1", "h2", "h3"}:
            self.parts.append("\n\n" + {"h1": "# ", "h2": "## ", "h3": "### "}[tag])
        elif tag == "li":
            self.parts.append("\n" + ("  " * self._list_level) + "- ")
        elif tag in {"ul", "ol"}:
            self._list_level += 1
            self.parts.append("\n")
        elif tag == "a":
            self._link_href = attrs_map.get("href")
            self.parts.append("[")
        elif tag in {"strong", "b"}:
            self.parts.append("**")
        elif tag in {"em", "i"}:
            self.parts.append("*")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"h1", "h2", "h3", "p", "div", "section", "li"}:
            self.parts.append("\n")
        elif tag in {"ul", "ol"}:
            self._list_level = max(0, self._list_level - 1)
            self.parts.append("\n")
        elif tag == "a":
            if self._link_href:
                self.parts.append(f"]({self._link_href})")
            else:
                self.parts.append("]")
            self._link_href = None
        elif tag in {"strong", "b", "em", "i"}:
            self.parts.append({"strong": "**", "b": "**", "em": "*", "i": "*"}[tag])

    def handle_data(self, data: str) -> None:
        self.parts.append(unescape(data))


def _html_to_markdown(html: str) -> str:
    parser = _MarkdownHTMLParser()
    parser.feed(html)
    text = "".join(parser.parts)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
