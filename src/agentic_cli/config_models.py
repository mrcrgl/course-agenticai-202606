from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BaseSystemPrompt:
    purpose: str
    instructions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AgentProfile:
    slug: str
    name: str
    default: bool
    model: str
    memory_strategies: tuple[str, ...]
    scorecards: tuple[str, ...]
    guardrail_sets: tuple[str, ...]
    tool_policy: tuple[str, ...]
    task_tool_policy: tuple[str, ...]
    role: str
    boundaries: tuple[str, ...]
    dos: tuple[str, ...]
    donts: tuple[str, ...]
    behaviour: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MemoryFieldSpec:
    name: str
    description: str
    optional: bool


@dataclass(frozen=True, slots=True)
class MemoryDerivationSpec:
    triggers: tuple[str, ...]
    prompt: str
    score_threshold: float


@dataclass(frozen=True, slots=True)
class MemoryRetentionSpec:
    max_items: int
    max_ttl: int
    prune_strategy: str


@dataclass(frozen=True, slots=True)
class MemoryInjectionSpec:
    last_n_entries: int
    inject_as: str
    top_k: int
    score_threshold: float


@dataclass(frozen=True, slots=True)
class MemoryStrategyProfile:
    slug: str
    name: str
    embedded: bool
    schema_fields: tuple[MemoryFieldSpec, ...]
    derivation: MemoryDerivationSpec
    retention: MemoryRetentionSpec
    injection: MemoryInjectionSpec


@dataclass(frozen=True, slots=True)
class MCPIntegrationProfile:
    key: str
    name: str
    url: str
    headers: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class FilesystemWhitelistProfile:
    paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ScorecardThresholds:
    green: float
    yellow: float


@dataclass(frozen=True, slots=True)
class ScorecardCheckSpec:
    slug: str
    enabled: bool
    weight: float
    sample_rate: float
    params: dict[str, object]


@dataclass(frozen=True, slots=True)
class ScorecardProfile:
    slug: str
    name: str
    event: str
    llm_sample_rate: float
    thresholds: ScorecardThresholds
    checks: tuple[ScorecardCheckSpec, ...]


@dataclass(frozen=True, slots=True)
class GuardrailRuleSpec:
    slug: str
    function: str
    params: dict[str, object]


@dataclass(frozen=True, slots=True)
class GuardrailSetProfile:
    slug: str
    name: str
    rules: tuple[GuardrailRuleSpec, ...]
