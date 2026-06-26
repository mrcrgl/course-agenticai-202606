from __future__ import annotations

from pathlib import Path
from typing import Any

from .builtin_tools import builtin_tool_specs, builtin_tool_summaries, execute_builtin_tool
from .config_loader import load_filesystem_whitelist
from .config_models import AgentProfile
from .mcp_tool_port import MCPToolPort, MCPToolPortError
from .skills_service import SkillService
from .tool_models import MCPServerStatus, ToolExecutionResult, ToolSummary


class ToolPortError(RuntimeError):
    pass


class ToolPort:
    def __init__(
        self,
        *,
        config_dir: Path,
        state_dir: Path,
        timeout_seconds: float,
        skill_service: SkillService,
    ) -> None:
        self.config_dir = config_dir
        self.state_dir = state_dir
        self.skill_service = skill_service
        self.project_root = config_dir.parent
        self.filesystem_whitelist = self._load_filesystem_whitelist()
        self.mcp = MCPToolPort(config_dir=config_dir, timeout_seconds=timeout_seconds)

    def list_tools(self, agent: AgentProfile) -> tuple[ToolSummary, ...]:
        return self.list_tools_for_policies(agent.tool_policy)

    def list_tools_for_policies(self, policies: tuple[str, ...]) -> tuple[ToolSummary, ...]:
        summaries = list(builtin_tool_summaries(policies))
        for tool in self.mcp.list_tools():
            summaries.append(
                ToolSummary(
                    name=tool.name,
                    description=tool.description,
                    available=self.is_enabled_by_policies(policies, tool.name),
                )
            )
        return tuple(summaries)

    def openai_tool_specs(self, agent: AgentProfile) -> list[dict[str, Any]]:
        return self.openai_tool_specs_for_policies(agent.tool_policy)

    def openai_tool_specs_for_policies(self, policies: tuple[str, ...]) -> list[dict[str, Any]]:
        specs = list(builtin_tool_specs(policies))
        for tool in self.mcp.openai_tool_specs():
            function = tool.get("function", {})
            tool_name = str(function.get("name", ""))
            if self.is_enabled_by_policies(policies, tool_name):
                specs.append(tool)
        return specs

    def list_mcp_servers(self) -> tuple[MCPServerStatus, ...]:
        return self.mcp.server_statuses()

    def execute(self, agent: AgentProfile, tool_name: str, arguments: dict[str, Any]) -> ToolExecutionResult:
        return self.execute_with_policies(agent, tool_name, arguments, agent.tool_policy)

    def execute_with_policies(
        self,
        agent: AgentProfile,
        tool_name: str,
        arguments: dict[str, Any],
        policies: tuple[str, ...],
    ) -> ToolExecutionResult:
        if not self.is_enabled_by_policies(policies, tool_name):
            raise ToolPortError(f"tool {tool_name} is not enabled for agent {agent.slug}")
        if self.mcp.resolve_tool(tool_name) is not None:
            try:
                return self.mcp.execute(tool_name, arguments)
            except MCPToolPortError as exc:
                raise ToolPortError(str(exc)) from exc
        if tool_name == "run_container_shell":
            arguments = dict(arguments)
            arguments["mount_dir"] = self._prepare_mount_dir(arguments.get("mount_dir"))
        try:
            return execute_builtin_tool(
                state_dir=self.state_dir,
                agent=agent,
                tool_name=tool_name,
                arguments=arguments,
                skill_service=self.skill_service,
            )
        except (ValueError, RuntimeError) as exc:
            raise ToolPortError(str(exc)) from exc

    def is_enabled(self, agent: AgentProfile, tool_name: str) -> bool:
        return self.is_enabled_by_policies(agent.tool_policy, tool_name)

    def is_enabled_by_policies(self, policies: tuple[str, ...], tool_name: str) -> bool:
        if not policies:
            return False
        return any(_policy_matches_tool_name(policy, tool_name) for policy in policies)

    def _load_filesystem_whitelist(self) -> tuple[Path, ...]:
        profile = load_filesystem_whitelist(self.config_dir)
        roots: list[Path] = []
        for raw_path in profile.paths:
            root = self._resolve_project_path(raw_path)
            if root not in roots:
                roots.append(root)
        return tuple(roots)

    def _prepare_mount_dir(self, mount_dir: object) -> str | None:
        if mount_dir is None:
            mount_dir = str(self.project_root)
        if not isinstance(mount_dir, str):
            raise ToolPortError("mount_dir must be a string")
        resolved = self._resolve_project_path(mount_dir)
        if not self._is_whitelisted(resolved):
            allowed = ", ".join(str(path) for path in self.filesystem_whitelist) or "none"
            raise ToolPortError(f"mount_dir is not whitelisted: {resolved} (allowed: {allowed})")
        return str(resolved)

    def _resolve_project_path(self, raw_path: str) -> Path:
        path = Path(raw_path).expanduser()
        if not path.is_absolute():
            path = self.project_root / path
        return path.resolve()

    def _is_whitelisted(self, path: Path) -> bool:
        for root in self.filesystem_whitelist:
            if path == root or path.is_relative_to(root):
                return True
        return False


def _policy_matches_tool_name(policy: str, tool_name: str) -> bool:
    if tool_name == policy or tool_name.startswith(policy):
        return True
    normalized = policy.rstrip(".")
    if not normalized:
        return False
    safe_prefix = normalized.replace(".", "__")
    if tool_name == safe_prefix or tool_name.startswith(safe_prefix):
        return True
    return False
