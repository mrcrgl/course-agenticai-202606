from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config_loader import load_agent_guardrail_sets
from .config_models import AgentProfile, GuardrailRuleSpec, GuardrailSetProfile
from .guardrail_checks import available_guardrail_checks


GUARDRAIL_REJECTED_EXIT_CODE = 2


class GuardrailConfigurationError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class GuardrailRejection:
    set_slug: str
    rule_slug: str
    function: str
    reason: str


class GuardrailService:
    def __init__(
        self,
        *,
        config_dir: Path,
        agent: AgentProfile,
    ) -> None:
        self.config_dir = config_dir
        self.agent = agent
        self.sets = load_agent_guardrail_sets(config_dir, agent)
        self._checks = available_guardrail_checks()
        self._validate_rules()

    def validate_user_prompt(self, prompt: str) -> GuardrailRejection | None:
        for guardrail_set in self.sets:
            for rule in guardrail_set.rules:
                check = self._checks[rule.function]
                reason = check(prompt, rule.params)
                if reason is not None:
                    return GuardrailRejection(
                        set_slug=guardrail_set.slug,
                        rule_slug=rule.slug,
                        function=rule.function,
                        reason=reason,
                    )
        return None

    def _validate_rules(self) -> None:
        for guardrail_set in self.sets:
            for rule in guardrail_set.rules:
                if rule.function not in self._checks:
                    raise GuardrailConfigurationError(
                        f"unknown guardrail function {rule.function!r} in {guardrail_set.slug}/{rule.slug}"
                    )


def describe_guardrail_sets(sets: tuple[GuardrailSetProfile, ...]) -> tuple[str, ...]:
    lines: list[str] = []
    for guardrail_set in sets:
        rule_names = ", ".join(_rule_label(rule) for rule in guardrail_set.rules) or "none"
        lines.append(f"{guardrail_set.slug}: {rule_names}")
    return tuple(lines)


def _rule_label(rule: GuardrailRuleSpec) -> str:
    return rule.slug if rule.slug == rule.function else f"{rule.slug} ({rule.function})"
