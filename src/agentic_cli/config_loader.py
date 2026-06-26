from __future__ import annotations

from pathlib import Path
from typing import Any

from .config_models import (
    AgentProfile,
    BaseSystemPrompt,
    FilesystemWhitelistProfile,
    GuardrailRuleSpec,
    GuardrailSetProfile,
    MCPIntegrationProfile,
    MemoryDerivationSpec,
    MemoryFieldSpec,
    MemoryInjectionSpec,
    MemoryRetentionSpec,
    MemoryStrategyProfile,
    ScorecardCheckSpec,
    ScorecardProfile,
    ScorecardThresholds,
)
from .yaml_store import read_yaml


def load_base_system_prompt(config_dir: Path) -> BaseSystemPrompt:
    data = read_yaml(config_dir / "base_system_prompt.yaml")
    if not isinstance(data, dict):
        raise ValueError("base_system_prompt.yaml must contain a mapping")
    return BaseSystemPrompt(
        purpose=str(data["purpose"]).strip(),
        instructions=_as_string_tuple(data.get("instructions", ())),
    )


def load_agent_profile(config_dir: Path, slug: str | None) -> AgentProfile:
    agent_path = _resolve_agent_path(config_dir, slug)
    return _load_agent_profile(agent_path)


def list_agent_profiles(config_dir: Path) -> tuple[AgentProfile, ...]:
    agents_dir = config_dir / "agents"
    profiles = tuple(_load_agent_profile(path) for path in sorted(agents_dir.glob("*.yaml")))
    return profiles


def load_memory_strategy(config_dir: Path, slug: str) -> MemoryStrategyProfile:
    strategy_path = config_dir / "memory" / f"{slug}.yaml"
    return _load_memory_strategy(strategy_path)


def list_memory_strategies(config_dir: Path) -> tuple[MemoryStrategyProfile, ...]:
    memory_dir = config_dir / "memory"
    if not memory_dir.exists():
        return ()
    return tuple(_load_memory_strategy(path) for path in sorted(memory_dir.glob("*.yaml")))


def load_scorecard_profile(config_dir: Path, slug: str) -> ScorecardProfile:
    scorecard_path = config_dir / "scorecards" / f"{slug}.yaml"
    return _load_scorecard_profile(scorecard_path)


def list_scorecard_profiles(config_dir: Path) -> tuple[ScorecardProfile, ...]:
    scorecards_dir = config_dir / "scorecards"
    if not scorecards_dir.exists():
        return ()
    return tuple(_load_scorecard_profile(path) for path in sorted(scorecards_dir.glob("*.yaml")))


def load_guardrail_set(config_dir: Path, slug: str) -> GuardrailSetProfile:
    guardrail_path = config_dir / "guardrails" / f"{slug}.yaml"
    return _load_guardrail_set(guardrail_path)


def list_guardrail_sets(config_dir: Path) -> tuple[GuardrailSetProfile, ...]:
    guardrails_dir = config_dir / "guardrails"
    if not guardrails_dir.exists():
        return ()
    return tuple(_load_guardrail_set(path) for path in sorted(guardrails_dir.glob("*.yaml")))


def load_mcp_integration(config_dir: Path, key: str) -> MCPIntegrationProfile:
    integration_path = config_dir / "integrations" / f"{key}.yaml"
    return _load_mcp_integration(integration_path, key=key)


def load_filesystem_whitelist(config_dir: Path) -> FilesystemWhitelistProfile:
    whitelist_path = config_dir / "filesystem_whitelist.yaml"
    return _load_filesystem_whitelist(whitelist_path)


def list_mcp_integrations(config_dir: Path) -> tuple[MCPIntegrationProfile, ...]:
    integrations_dir = config_dir / "integrations"
    if not integrations_dir.exists():
        return ()
    return tuple(_load_mcp_integration(path) for path in sorted(integrations_dir.glob("*.yaml")))


def load_agent_memory_strategies(config_dir: Path, agent: AgentProfile) -> tuple[MemoryStrategyProfile, ...]:
    return tuple(load_memory_strategy(config_dir, slug) for slug in agent.memory_strategies)


def load_agent_scorecards(config_dir: Path, agent: AgentProfile) -> tuple[ScorecardProfile, ...]:
    return tuple(load_scorecard_profile(config_dir, slug) for slug in agent.scorecards)


def load_agent_guardrail_sets(config_dir: Path, agent: AgentProfile) -> tuple[GuardrailSetProfile, ...]:
    return tuple(load_guardrail_set(config_dir, slug) for slug in agent.guardrail_sets)


def _resolve_agent_path(config_dir: Path, slug: str | None) -> Path:
    agents_dir = config_dir / "agents"
    if slug:
        return agents_dir / f"{slug}.yaml"

    default_agent = _find_default_agent_path(agents_dir)
    if default_agent is None:
        raise ValueError(f"{agents_dir} does not define a default agent")
    return default_agent


def _as_string_tuple(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value.strip(),) if value.strip() else ()
    if not isinstance(value, (list, tuple)):
        return (str(value).strip(),)
    return tuple(str(item).strip() for item in value if str(item).strip())


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1", "on"}:
            return True
        if normalized in {"false", "no", "0", "off", ""}:
            return False
    return bool(value)


def _find_default_agent_path(agents_dir: Path) -> Path | None:
    candidates: list[Path] = []
    for path in sorted(agents_dir.glob("*.yaml")):
        data = read_yaml(path)
        if isinstance(data, dict) and _as_bool(data.get("default", False)):
            candidates.append(path)
    if len(candidates) > 1:
        names = ", ".join(path.name for path in candidates)
        raise ValueError(f"multiple default agents configured: {names}")
    return candidates[0] if candidates else None


def _load_agent_profile(agent_path: Path) -> AgentProfile:
    data = read_yaml(agent_path)
    if not isinstance(data, dict):
        raise ValueError(f"{agent_path} must contain a mapping")
    return AgentProfile(
        slug=str(data["slug"]).strip(),
        name=str(data["name"]).strip(),
        default=_as_bool(data.get("default", False)),
        model=str(data.get("model", "")).strip(),
        memory_strategies=_as_string_tuple(data.get("memory_strategies", ())),
        scorecards=_as_string_tuple(data.get("scorecards", ())),
        guardrail_sets=_as_string_tuple(data.get("guardrail_sets", ())),
        tool_policy=_as_string_tuple(data.get("tool_policy", ())),
        task_tool_policy=_as_string_tuple(data.get("task_tool_policy", ())),
        role=str(data["role"]).strip(),
        boundaries=_as_string_tuple(data.get("boundaries", ())),
        dos=_as_string_tuple(data.get("dos", ())),
        donts=_as_string_tuple(data.get("donts", ())),
        behaviour=_as_string_tuple(data.get("behaviour", ())),
    )


def _load_memory_strategy(strategy_path: Path) -> MemoryStrategyProfile:
    data = read_yaml(strategy_path)
    if not isinstance(data, dict):
        raise ValueError(f"{strategy_path} must contain a mapping")

    schema = data.get("schema", {})
    if not isinstance(schema, dict):
        raise ValueError(f"{strategy_path} schema must contain a mapping")

    derivation = data.get("derivation", {})
    if not isinstance(derivation, dict):
        raise ValueError(f"{strategy_path} derivation must contain a mapping")

    retention = data.get("retention", {})
    if not isinstance(retention, dict):
        raise ValueError(f"{strategy_path} retention must contain a mapping")

    injection = data.get("injection", {})
    if not isinstance(injection, dict):
        raise ValueError(f"{strategy_path} injection must contain a mapping")

    return MemoryStrategyProfile(
        slug=str(data["slug"]).strip(),
        name=str(data["name"]).strip(),
        embedded=_as_bool(data.get("embedded", False)),
        schema_fields=_load_memory_fields(schema.get("fields", ())),
        derivation=MemoryDerivationSpec(
            triggers=_as_string_tuple(derivation.get("trigger", ())),
            prompt=str(derivation["prompt"]).strip(),
            score_threshold=float(derivation.get("score_threshold", 0.0)),
        ),
        retention=MemoryRetentionSpec(
            max_items=int(retention.get("max_items", 0)),
            max_ttl=int(retention.get("max_ttl", 0)),
            prune_strategy=str(retention.get("prune_strategy", "oldest_first")).strip(),
        ),
        injection=MemoryInjectionSpec(
            last_n_entries=int(injection.get("last_n_entries", 0)),
            inject_as=str(injection.get("inject_as", "system_prompt")).strip(),
            top_k=int(injection.get("top_k", 0)),
            score_threshold=float(
                injection.get("score_threshold", injection.get("score_thrshold", 0.0))
            ),
        ),
    )


def _load_memory_fields(value: object) -> tuple[MemoryFieldSpec, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError("schema.fields must contain a list")
    fields: list[MemoryFieldSpec] = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("schema.fields entries must contain mappings")
        fields.append(
            MemoryFieldSpec(
                name=str(item["name"]).strip(),
                description=str(item["description"]).strip(),
                optional=_as_bool(item.get("optional", False)),
            )
        )
    return tuple(fields)


def _load_scorecard_profile(path: Path) -> ScorecardProfile:
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping")

    thresholds = data.get("thresholds", {})
    if not isinstance(thresholds, dict):
        raise ValueError(f"{path} thresholds must contain a mapping")

    checks = data.get("checks", {})
    if not isinstance(checks, dict):
        raise ValueError(f"{path} checks must contain a mapping")

    return ScorecardProfile(
        slug=str(data["slug"]).strip(),
        name=str(data.get("name", data["slug"])).strip(),
        event=str(data.get("event", "on_llm_reply")).strip(),
        llm_sample_rate=float(data.get("llm_sample_rate", 0.0)),
        thresholds=ScorecardThresholds(
            green=float(thresholds.get("green", 0.8)),
            yellow=float(thresholds.get("yellow", 0.6)),
        ),
        checks=_load_scorecard_checks(checks),
    )


def _load_scorecard_checks(checks: dict[object, object]) -> tuple[ScorecardCheckSpec, ...]:
    loaded: list[ScorecardCheckSpec] = []
    for slug, raw_spec in checks.items():
        if not isinstance(raw_spec, dict):
            raise ValueError(f"scorecard check {slug} must contain a mapping")
        params = dict(raw_spec)
        enabled = _as_bool(params.pop("enabled", True))
        weight = float(params.pop("weight", 1.0))
        sample_rate = float(params.pop("sample_rate", 1.0))
        loaded.append(
            ScorecardCheckSpec(
                slug=str(slug).strip(),
                enabled=enabled,
                weight=weight,
                sample_rate=sample_rate,
                params=params,
            )
        )
    return tuple(loaded)


def _load_guardrail_set(path: Path) -> GuardrailSetProfile:
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping")

    rules = data.get("rules", ())
    if not isinstance(rules, list):
        raise ValueError(f"{path} rules must contain a list")

    return GuardrailSetProfile(
        slug=str(data["slug"]).strip(),
        name=str(data.get("name", data["slug"])).strip(),
        rules=_load_guardrail_rules(rules),
    )


def _load_guardrail_rules(rules: list[object]) -> tuple[GuardrailRuleSpec, ...]:
    loaded: list[GuardrailRuleSpec] = []
    for item in rules:
        if not isinstance(item, dict):
            raise ValueError("guardrail rule entries must contain mappings")
        params = item.get("params", {})
        if not isinstance(params, dict):
            raise ValueError("guardrail rule params must contain a mapping")
        function = str(item.get("function", item.get("check", ""))).strip()
        if not function:
            raise ValueError("guardrail rule must define a function")
        loaded.append(
            GuardrailRuleSpec(
                slug=str(item.get("slug", function)).strip(),
                function=function,
                params=dict(params),
            )
        )
    return tuple(loaded)


def _load_mcp_integration(path: Path, *, key: str | None = None) -> MCPIntegrationProfile:
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping")

    config_key = str(data.get("key", key or path.stem)).strip()
    if not config_key:
        raise ValueError(f"{path} must define a non-empty key")

    url = str(data["url"]).strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"{path} url must use http or https")

    headers = data.get("headers", {})
    if not isinstance(headers, dict):
        raise ValueError(f"{path} headers must contain a mapping")

    return MCPIntegrationProfile(
        key=config_key,
        name=str(data.get("name", config_key)).strip() or config_key,
        url=url,
        headers=tuple(
            (str(header_name).strip(), str(header_value).strip())
            for header_name, header_value in headers.items()
            if str(header_name).strip() and str(header_value).strip()
        ),
    )


def _load_filesystem_whitelist(path: Path) -> FilesystemWhitelistProfile:
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a mapping")

    paths = data.get("paths", ())
    if isinstance(paths, str):
        values = [paths]
    elif isinstance(paths, (list, tuple)):
        values = list(paths)
    else:
        raise ValueError(f"{path} paths must contain a list")

    normalized = tuple(str(item).strip() for item in values if str(item).strip())
    return FilesystemWhitelistProfile(paths=normalized)
