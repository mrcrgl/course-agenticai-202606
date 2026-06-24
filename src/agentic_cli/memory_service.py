from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import yaml

from .config_loader import load_agent_memory_strategies
from .config_models import AgentProfile, BaseSystemPrompt, MemoryStrategyProfile
from .embedding_service import fetch_embedding
from .memory_store import load_memory_records, memory_stats, prune_memory_records, write_memory_record
from .qdrant_store import QdrantStoreError, ensure_collection, search_points, upsert_point
from .transport import ChatTransportError, request_chat_completion
from .ui import render_section

QDRANT_MEMORY_COLLECTION = "agentic_memory"


class MemoryManager:
    def __init__(
        self,
        *,
        config_dir: Path,
        state_dir: Path,
        agent: AgentProfile,
        base_prompt: BaseSystemPrompt,
        model: str,
        embedding_model: str,
        api_base_url: str,
        api_key: str,
        qdrant_url: str,
        timeout_seconds: float,
    ) -> None:
        self.config_dir = config_dir
        self.state_dir = state_dir
        self.agent = agent
        self.base_prompt = base_prompt
        self.model = model
        self.embedding_model = embedding_model
        self.api_base_url = api_base_url
        self.api_key = api_key
        self.qdrant_url = qdrant_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.strategies = load_agent_memory_strategies(config_dir, agent)
        self._embedding_cache: dict[str, list[float]] = {}
        for strategy in self.strategies:
            if strategy.injection.inject_as != "system_prompt":
                raise ValueError(f"{strategy.slug} injection.inject_as must be system_prompt")

    def injection_messages(self, user_message: str) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        for strategy in self.strategies:
            recent_entries = self._recent_memory_entries(strategy)
            semantic_entries = self._semantic_memory_entries(strategy, user_message)
            if not recent_entries and not semantic_entries:
                continue

            payload: dict[str, Any] = {}
            if recent_entries:
                payload["recent_entries"] = [entry["data"] for entry in recent_entries]
            if semantic_entries:
                payload["semantic_matches"] = [
                    {
                        "score": match.score,
                        "data": match.payload.get("data", {}),
                        "turn": match.payload.get("turn"),
                        "created_at": match.payload.get("created_at"),
                    }
                    for match in semantic_entries
                ]

            rendered = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).strip()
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
            return render_section("Memory Statistics", ["No active memory strategies."])

        lines = []
        for strategy in self.strategies:
            records = load_memory_records(self.state_dir, self.agent.slug, strategy.slug)
            stats = memory_stats(records)
            lines.append(
                f"- {strategy.slug}: count={stats['count']} latest_turn={stats['latest_turn']} latest_at={stats['latest_created_at']} latest_score={stats['latest_score']} embedded={strategy.embedded}"
            )
        return render_section("Memory Statistics", lines)

    def derive(self, *, trigger: str, turn: int, transcript: list[dict[str, str]]) -> None:
        for strategy in self.strategies:
            if trigger not in strategy.derivation.triggers:
                continue
            try:
                self._derive_strategy(strategy, trigger=trigger, turn=turn, transcript=transcript)
            except (ChatTransportError, QdrantStoreError, ValueError, TypeError, yaml.YAMLError) as exc:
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

        memory_text = _render_memory_text(data)
        qdrant_point_id = None
        if strategy.embedded:
            qdrant_point_id = self._store_embedded_memory(
                strategy=strategy,
                turn=turn,
                score=score,
                data=data,
                raw_output=raw_text,
                memory_text=memory_text,
            )

        write_memory_record(
            self.state_dir,
            agent_slug=self.agent.slug,
            strategy_slug=strategy.slug,
            trigger=trigger,
            turn=turn,
            score=score,
            data=data,
            raw_output=raw_text,
            embedded=strategy.embedded,
            embedding_model=self.embedding_model if strategy.embedded else None,
            qdrant_collection=QDRANT_MEMORY_COLLECTION if strategy.embedded else None,
            qdrant_point_id=qdrant_point_id,
            memory_text=memory_text if strategy.embedded else None,
        )
        prune_memory_records(
            self.state_dir,
            agent_slug=self.agent.slug,
            strategy_slug=strategy.slug,
            max_items=strategy.retention.max_items,
            max_ttl=strategy.retention.max_ttl,
            prune_strategy=strategy.retention.prune_strategy,
        )

    def _store_embedded_memory(
        self,
        *,
        strategy: MemoryStrategyProfile,
        turn: int,
        score: float,
        data: dict[str, Any],
        raw_output: str,
        memory_text: str,
    ) -> str:
        embedding = self._embedding_for(memory_text)
        ensure_collection(
            base_url=self.qdrant_url,
            api_key=self.api_key,
            collection_name=QDRANT_MEMORY_COLLECTION,
            vector_size=len(embedding),
            timeout_seconds=self.timeout_seconds,
        )
        payload = {
            "agent_slug": self.agent.slug,
            "strategy_slug": strategy.slug,
            "turn": turn,
            "created_at": int(time.time()),
            "score": score,
            "data": data,
            "raw_output": raw_output,
            "memory_text": memory_text,
            "embedded": True,
            "embedding_model": self.embedding_model,
        }
        return upsert_point(
            base_url=self.qdrant_url,
            api_key=self.api_key,
            collection_name=QDRANT_MEMORY_COLLECTION,
            vector=embedding,
            payload=payload,
            timeout_seconds=self.timeout_seconds,
        )

    def _recent_memory_entries(self, strategy: MemoryStrategyProfile) -> list[dict[str, Any]]:
        if strategy.injection.last_n_entries <= 0:
            return []
        records = load_memory_records(self.state_dir, self.agent.slug, strategy.slug)
        return records[-strategy.injection.last_n_entries :]

    def _semantic_memory_entries(self, strategy: MemoryStrategyProfile, user_message: str):
        if not strategy.embedded or strategy.injection.top_k <= 0:
            return []
        try:
            embedding = self._embedding_for(user_message)
            ensure_collection(
                base_url=self.qdrant_url,
                api_key=self.api_key,
                collection_name=QDRANT_MEMORY_COLLECTION,
                vector_size=len(embedding),
                timeout_seconds=self.timeout_seconds,
            )
            results = search_points(
                base_url=self.qdrant_url,
                api_key=self.api_key,
                collection_name=QDRANT_MEMORY_COLLECTION,
                vector=embedding,
                timeout_seconds=self.timeout_seconds,
                top_k=strategy.injection.top_k,
                score_threshold=strategy.injection.score_threshold,
                filter_=_semantic_filter(self.agent.slug, strategy.slug),
            )
            return results
        except (ChatTransportError, QdrantStoreError, ValueError) as exc:
            print(f"Memory injection search failed for {strategy.slug}: {exc}")
            return []

    def _embedding_for(self, text: str) -> list[float]:
        key = text.strip()
        if key in self._embedding_cache:
            return self._embedding_cache[key]
        embedding = fetch_embedding(
            api_base_url=self.api_base_url,
            api_key=self.api_key,
            model=self.embedding_model,
            text=text,
            timeout_seconds=self.timeout_seconds,
        )
        self._embedding_cache[key] = embedding
        return embedding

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


def _render_memory_text(data: dict[str, Any]) -> str:
    payload = {key: value for key, value in data.items() if key != "score"}
    return yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).strip()


def _semantic_filter(agent_slug: str, strategy_slug: str) -> dict[str, Any]:
    return {
        "must": [
            {"key": "agent_slug", "match": {"value": agent_slug}},
            {"key": "strategy_slug", "match": {"value": strategy_slug}},
            {"key": "embedded", "match": {"value": True}},
        ]
    }
