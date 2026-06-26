from __future__ import annotations

import hashlib
import json
import math
import time
from typing import Any

import yaml

from .config_loader import load_agent_scorecards
from .config_models import AgentProfile, ScorecardCheckSpec, ScorecardProfile
from .scorecard_models import (
    ScorecardCheckResult,
    ScorecardReplyEvent,
    ScorecardResult,
)
from .scorecard_store import write_scorecard_result
from .settings import AppSettings
from .transport import ChatTransportError, request_chat_completion


LLM_CHECKS = {"content_language"}


class ScorecardService:
    def __init__(
        self,
        *,
        settings: AppSettings,
        agent: AgentProfile,
        model: str,
    ) -> None:
        self.settings = settings
        self.agent = agent
        self.model = model
        self.profiles = load_agent_scorecards(settings.config_dir, agent)

    def evaluate_on_llm_reply(self, event: ScorecardReplyEvent) -> tuple[ScorecardResult, ...]:
        results: list[ScorecardResult] = []
        if not self.profiles:
            return ()

        metrics = self._metrics(event)
        for profile in self.profiles:
            if profile.event != "on_llm_reply":
                continue
            checks = tuple(
                result
                for check in profile.checks
                if check.enabled
                for result in [self._evaluate_check(profile, check, event, metrics)]
                if result is not None
            )
            weighted = [
                check for check in checks if not check.skipped and check.weight > 0.0
            ]
            total_weight = sum(check.weight for check in weighted)
            score = (
                sum(check.score * check.weight for check in weighted) / total_weight
                if total_weight > 0.0
                else 0.0
            )
            result = ScorecardResult(
                timestamp=int(time.time() * 1000),
                event="on_llm_reply",
                agent_slug=event.agent_slug,
                turn=event.turn,
                scorecard_slug=profile.slug,
                scorecard_name=profile.name,
                score=_clamp(score),
                status=_status_for_score(score, profile),
                metrics=metrics,
                checks=checks,
            )
            write_scorecard_result(self.settings.state_dir, result)
            results.append(result)
        return tuple(results)

    def _metrics(self, event: ScorecardReplyEvent) -> dict[str, Any]:
        usage = event.usage or {}
        prompt_tokens = _int_or_none(usage.get("prompt_tokens"))
        completion_tokens = _int_or_none(usage.get("completion_tokens"))
        total_tokens = _int_or_none(usage.get("total_tokens"))
        input_tokens_estimated = prompt_tokens is None
        output_tokens_estimated = completion_tokens is None

        input_tokens = prompt_tokens or _estimate_tokens(json.dumps(event.messages))
        output_tokens = completion_tokens or _estimate_tokens(event.assistant_message)
        if total_tokens is None:
            total_tokens = input_tokens + output_tokens

        return {
            "word_count": len(event.assistant_message.split()),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "tokens_estimated": input_tokens_estimated or output_tokens_estimated,
            "time_to_first_token_seconds": (
                max(0.0, event.first_token_at - event.started_at)
                if event.first_token_at is not None
                else None
            ),
            "tools_called": len(event.tool_trace),
            "tools_available": event.tools_available,
            "latency_seconds": max(0.0, event.finished_at - event.started_at),
        }

    def _evaluate_check(
        self,
        profile: ScorecardProfile,
        check: ScorecardCheckSpec,
        event: ScorecardReplyEvent,
        metrics: dict[str, Any],
    ) -> ScorecardCheckResult | None:
        if check.slug in LLM_CHECKS:
            return self._evaluate_llm_check(profile, check, event)

        value = metrics.get(_metric_name_for_check(check.slug))
        if value is None:
            return ScorecardCheckResult(
                slug=check.slug,
                score=0.0,
                weight=check.weight,
                value=None,
                sampled=False,
                skipped=True,
                reason="metric unavailable",
            )
        return ScorecardCheckResult(
            slug=check.slug,
            score=_numeric_score(float(value), check.params),
            weight=check.weight,
            value=value,
            sampled=False,
            skipped=False,
            reason="",
        )

    def _evaluate_llm_check(
        self,
        profile: ScorecardProfile,
        check: ScorecardCheckSpec,
        event: ScorecardReplyEvent,
    ) -> ScorecardCheckResult:
        sample_rate = min(1.0, max(0.0, profile.llm_sample_rate * check.sample_rate))
        sampled = _sampled(
            agent_slug=event.agent_slug,
            scorecard_slug=profile.slug,
            check_slug=check.slug,
            turn=event.turn,
            sample_rate=sample_rate,
        )
        if not sampled:
            return ScorecardCheckResult(
                slug=check.slug,
                score=0.0,
                weight=check.weight,
                value=None,
                sampled=False,
                skipped=True,
                reason="not sampled",
            )

        if check.slug == "content_language":
            return self._detect_content_language(check, event)

        return ScorecardCheckResult(
            slug=check.slug,
            score=0.0,
            weight=check.weight,
            value=None,
            sampled=True,
            skipped=True,
            reason="unknown llm check",
        )

    def _detect_content_language(
        self,
        check: ScorecardCheckSpec,
        event: ScorecardReplyEvent,
    ) -> ScorecardCheckResult:
        expected = str(check.params.get("expected", "en")).strip().lower()
        messages = [
            {
                "role": "system",
                "content": (
                    "Detect the language of the assistant response. "
                    "Return only JSON with keys language and confidence. "
                    "Use a short lowercase ISO language code like en or de."
                ),
            },
            {"role": "user", "content": event.assistant_message},
        ]
        try:
            response = request_chat_completion(
                api_base_url=self.settings.api_base_url,
                api_key=self.settings.api_key,
                model=self.model,
                messages=messages,
                tools=None,
                timeout_seconds=self.settings.timeout_seconds,
            )
            content = _first_message_content(response)
            parsed = _parse_mapping(content)
            language = str(parsed.get("language", "")).strip().lower()
            confidence = float(parsed.get("confidence", 0.0))
        except (ChatTransportError, KeyError, TypeError, ValueError, json.JSONDecodeError, yaml.YAMLError) as exc:
            return ScorecardCheckResult(
                slug=check.slug,
                score=0.0,
                weight=check.weight,
                value={"expected": expected},
                sampled=True,
                skipped=True,
                reason=f"language detection failed: {exc}",
            )

        score = _clamp(confidence if language == expected else 0.0)
        return ScorecardCheckResult(
            slug=check.slug,
            score=score,
            weight=check.weight,
            value={
                "expected": expected,
                "detected": language,
                "confidence": confidence,
            },
            sampled=True,
            skipped=False,
            reason="",
        )


def _metric_name_for_check(check_slug: str) -> str:
    aliases = {
        "time_to_first_token": "time_to_first_token_seconds",
        "latency": "latency_seconds",
    }
    return aliases.get(check_slug, check_slug)


def _numeric_score(value: float, params: dict[str, object]) -> float:
    direction = str(params.get("direction", "range")).strip()
    minimum = _float_or_none(params.get("min"))
    target = _float_or_none(params.get("target"))
    maximum = _float_or_none(params.get("max"))

    if direction == "lower_is_better":
        if target is None:
            target = 0.0
        if maximum is None or maximum <= target:
            return 1.0 if value <= target else 0.0
        if value <= target:
            return 1.0
        return _clamp(1.0 - ((value - target) / (maximum - target)))

    if direction == "higher_is_better":
        if target is None:
            target = minimum if minimum is not None else value
        if minimum is None or target <= minimum:
            return 1.0 if value >= target else 0.0
        if value >= target:
            return 1.0
        return _clamp((value - minimum) / (target - minimum))

    if minimum is not None and value < minimum:
        if minimum <= 0:
            return 0.0
        return _clamp(value / minimum)
    if maximum is not None and value > maximum:
        if maximum <= 0:
            return 0.0
        return _clamp(maximum / value)
    return 1.0


def _status_for_score(score: float, profile: ScorecardProfile) -> str:
    if score >= profile.thresholds.green:
        return "green"
    if score >= profile.thresholds.yellow:
        return "yellow"
    return "red"


def _sampled(
    *,
    agent_slug: str,
    scorecard_slug: str,
    check_slug: str,
    turn: int,
    sample_rate: float,
) -> bool:
    if sample_rate <= 0.0:
        return False
    if sample_rate >= 1.0:
        return True
    key = f"{agent_slug}:{scorecard_slug}:{check_slug}:{turn}".encode("utf-8")
    digest = hashlib.sha256(key).digest()
    value = int.from_bytes(digest[:8], "big") / float(2**64 - 1)
    return value <= sample_rate


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def _first_message_content(response: dict[str, Any]) -> str:
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    message = choices[0].get("message", {})
    if not isinstance(message, dict):
        return ""
    return str(message.get("content", ""))


def _parse_mapping(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`").strip()
        if stripped.startswith(("json", "yaml")):
            stripped = stripped.split(None, 1)[1] if len(stripped.split(None, 1)) > 1 else ""
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        parsed = yaml.safe_load(stripped)
    return parsed if isinstance(parsed, dict) else {}


def _int_or_none(value: object) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float_or_none(value: object) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))
