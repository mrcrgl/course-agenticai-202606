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


@dataclass(frozen=True, slots=True)
class MemoryStrategyProfile:
    slug: str
    name: str
    schema_fields: tuple[MemoryFieldSpec, ...]
    derivation: MemoryDerivationSpec
    retention: MemoryRetentionSpec
    injection: MemoryInjectionSpec
