from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .config_loader import load_agent_memory_strategies
from .config_models import AgentProfile, BaseSystemPrompt, MemoryStrategyProfile
from .memory_store import load_memory_records, memory_stats, prune_memory_records, write_memory_record
from .transport import ChatTransportError, request_chat_completion


class MemoryManager:
    def __init__(
        self,
        *,
        config_dir: Path,
        state_dir: Path,
        agent: AgentProfile,
        base_prompt: BaseSystemPrompt,
        model: str,
        api_base_url: str,
        api_key: str,
        timeout_seconds: float,
    ) -> None:
        self.config_dir = config_dir
        self.state_dir = state_dir
        self.agent = agent
        self.base_prompt = base_prompt
        self.model = model
        self.api_base_url = api_base_url
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.strategies = load_agent_memory_strategies(config_dir, agent)
        for strategy in self.strategies:
            if strategy.injection.inject_as != "system_prompt":
                raise ValueError(f"{strategy.slug} injection.inject_as must be system_prompt")

    def injection_messages(self) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        for strategy in self.strategies:
            entries = load_memory_records(self.state_dir, self.agent.slug, strategy.slug)
            if not entries:
                continue
            if strategy.injection.last_n_entries <= 0:
                continue
            recent_entries = entries[-strategy.injection.last_n_entries :]
            rendered = yaml.safe_dump(
                {
                    "strategy": strategy.slug,
                    "entries": [entry["data"] for entry in recent_entries],
                },
                sort_keys=False,
                allow_unicode=True,
            ).strip()
            if rendered:
                messages.append(
                    {
                        "role": "system",
                        "content": f"Memory injection for {strategy.slug}:\n{rendered}",
                    }
                )
        return messages

    def stats_text(self) -> str:
        if not self.strategies:
            return "No active memory strategies."

        lines = ["Memory statistics:"]
        for strategy in self.strategies:
            records = load_memory_records(self.state_dir, self.agent.slug, strategy.slug)
            stats = memory_stats(records)
            lines.append(
                f"- {strategy.slug}: count={stats['count']} latest_turn={stats['latest_turn']} latest_at={stats['latest_created_at']} latest_score={stats['latest_score']}"
            )
        return "\n".join(lines)

    def derive(self, *, trigger: str, turn: int, transcript: list[dict[str, str]]) -> None:
        for strategy in self.strategies:
            if trigger not in strategy.derivation.triggers:
                continue
            try:
                self._derive_strategy(strategy, trigger=trigger, turn=turn, transcript=transcript)
            except (ChatTransportError, ValueError, TypeError, yaml.YAMLError) as exc:
                print(f"Memory derivation failed for {strategy.slug}: {exc}")

    def _derive_strategy(
        self,
        strategy: MemoryStrategyProfile,
        *,
        trigger: str,
        turn: int,
        transcript: list[dict[str, str]],
    ) -> None:
        existing_records = load_memory_records(self.state_dir, self.agent.slug, strategy.slug)
        prompt_messages = self._build_derivation_messages(strategy, transcript=transcript, existing_records=existing_records)
        response = request_chat_completion(
            api_base_url=self.api_base_url,
            api_key=self.api_key,
            model=self.model,
            messages=prompt_messages,
            timeout_seconds=self.timeout_seconds,
        )
        raw_text = _extract_message_text(response)
        parsed = _parse_memory_yaml(raw_text, strategy)
        score = float(parsed.get("score", 0.0) or 0.0)
        data = _normalize_memory_data(parsed, strategy)
        if score < strategy.derivation.score_threshold:
            return

        write_memory_record(
            self.state_dir,
            agent_slug=self.agent.slug,
            strategy_slug=strategy.slug,
            trigger=trigger,
            turn=turn,
            score=score,
            data=data,
            raw_output=raw_text,
        )
        prune_memory_records(
            self.state_dir,
            agent_slug=self.agent.slug,
            strategy_slug=strategy.slug,
            max_items=strategy.retention.max_items,
            max_ttl=strategy.retention.max_ttl,
            prune_strategy=strategy.retention.prune_strategy,
        )

    def _build_derivation_messages(
        self,
        strategy: MemoryStrategyProfile,
        *,
        transcript: list[dict[str, str]],
        existing_records: list[dict[str, Any]],
    ) -> list[dict[str, str]]:
        schema_text = yaml.safe_dump(
            {
                "schema_fields": [
                    {
                        "name": field.name,
                        "description": field.description,
                        "optional": field.optional,
                    }
                    for field in strategy.schema_fields
                ],
            },
            sort_keys=False,
            allow_unicode=True,
        ).strip()
        existing_text = yaml.safe_dump(
            {"existing_memory_entries": [record.get("data", {}) for record in existing_records]},
            sort_keys=False,
            allow_unicode=True,
        ).strip()
        transcript_text = yaml.safe_dump(
            {"transcript": transcript},
            sort_keys=False,
            allow_unicode=True,
        ).strip()

        return [
            {
                "role": "system",
                "content": "You derive agent memory entries from a conversation.",
            },
            {
                "role": "system",
                "content": yaml.safe_dump(
                    {
                        "base_system_prompt": {
                            "purpose": self.base_prompt.purpose,
                            "instructions": list(self.base_prompt.instructions),
                        }
                    },
                    sort_keys=False,
                    allow_unicode=True,
                ).strip(),
            },
            {
                "role": "system",
                "content": strategy.derivation.prompt,
            },
            {
                "role": "system",
                "content": f"Schema:\n{schema_text}\n\nOutput:\nReturn YAML only. Include a numeric score between 0.0 and 1.0 under `score`.",
            },
            {
                "role": "system",
                "content": f"Existing memory:\n{existing_text}",
            },
            {
                "role": "user",
                "content": f"Conversation transcript:\n{transcript_text}",
            },
        ]


def _extract_message_text(response: dict[str, Any]) -> str:
    choices = response.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    return "" if content is None else str(content)


def _parse_memory_yaml(raw_text: str, strategy: MemoryStrategyProfile) -> dict[str, Any]:
    data = yaml.safe_load(raw_text) if raw_text.strip() else {}
    if isinstance(data, dict):
        return data
    return _fallback_memory_data(raw_text, strategy)


def _fallback_memory_data(raw_text: str, strategy: MemoryStrategyProfile) -> dict[str, Any]:
    data: dict[str, Any] = {}
    if strategy.schema_fields:
        data[strategy.schema_fields[0].name] = raw_text.strip()
    data["score"] = 0.0
    return data


def _normalize_memory_data(data: dict[str, Any], strategy: MemoryStrategyProfile) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for field in strategy.schema_fields:
        value = data.get(field.name, "")
        if value is None and not field.optional:
            value = ""
        normalized[field.name] = value
    score = float(data.get("score", 0.0) or 0.0)
    normalized["score"] = max(0.0, min(1.0, score))
    return normalized
