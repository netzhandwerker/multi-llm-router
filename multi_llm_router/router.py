"""The Router — picks a provider, calls it, falls back on error, logs cost."""
from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from multi_llm_router.pricing import estimate_cost
from multi_llm_router.profiles import DEFAULT_PROFILES, DEFAULT_MODELS, CHEAP_MODELS


class RouterError(Exception):
    """All providers failed."""


@dataclass
class ChatResponse:
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int
    fallback_from: list[str] = field(default_factory=list)


class Router:
    def __init__(
        self,
        preference: list[str] | None = None,
        task_profiles: dict[str, list[str]] | None = None,
        models: dict[str, str] | None = None,
        max_retries_per_provider: int = 2,
        timeout_seconds: float = 30.0,
        telemetry_file: str | None = None,
    ) -> None:
        self.preference = preference or DEFAULT_PROFILES[None]
        self.task_profiles = task_profiles or DEFAULT_PROFILES
        self.models = {**DEFAULT_MODELS, **(models or {})}
        self.max_retries = max_retries_per_provider
        self.timeout = timeout_seconds
        self.telemetry_file = telemetry_file

    async def chat(
        self,
        messages: list[dict[str, str]],
        system: str = "",
        task: str | None = None,
        max_tokens: int = 1024,
        cheap: bool = False,
    ) -> ChatResponse:
        providers = self.task_profiles.get(task, self.preference)
        models = CHEAP_MODELS if cheap else self.models

        attempted: list[str] = []
        last_error: Exception | None = None

        for provider in providers:
            if not self._provider_configured(provider):
                continue
            try:
                model = models[provider]
                t0 = time.time()
                text, in_tokens, out_tokens = await asyncio.wait_for(
                    self._call_provider(provider, model, messages, system, max_tokens),
                    timeout=self.timeout,
                )
                latency_ms = int((time.time() - t0) * 1000)
                cost = estimate_cost(provider, model, in_tokens, out_tokens)
                response = ChatResponse(
                    text=text,
                    provider=provider,
                    model=model,
                    input_tokens=in_tokens,
                    output_tokens=out_tokens,
                    cost_usd=cost,
                    latency_ms=latency_ms,
                    fallback_from=attempted,
                )
                self._log_telemetry(response, task)
                return response
            except Exception as e:
                last_error = e
                attempted.append(provider)
                continue

        raise RouterError(f"All providers failed. Attempted: {attempted}. Last error: {last_error!r}")

    def _provider_configured(self, provider: str) -> bool:
        keys = {
            "anthropic": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "bedrock": "AWS_ACCESS_KEY_ID",
        }
        return bool(os.getenv(keys.get(provider, "")))

    async def _call_provider(self, provider: str, model: str, messages: list[dict], system: str, max_tokens: int):
        if provider == "anthropic":
            from multi_llm_router.providers import anthropic as p
            return await p.call(model, messages, system, max_tokens)
        if provider == "openai":
            from multi_llm_router.providers import openai as p
            return await p.call(model, messages, system, max_tokens)
        if provider == "gemini":
            from multi_llm_router.providers import gemini as p
            return await p.call(model, messages, system, max_tokens)
        if provider == "bedrock":
            from multi_llm_router.providers import bedrock as p
            return await p.call(model, messages, system, max_tokens)
        raise ValueError(f"Unknown provider: {provider}")

    def _log_telemetry(self, response: ChatResponse, task: str | None) -> None:
        if not self.telemetry_file:
            return
        record = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "provider": response.provider,
            "model": response.model,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "cost_usd": response.cost_usd,
            "latency_ms": response.latency_ms,
            "task": task,
            "fallback_from": response.fallback_from or None,
        }
        p = Path(self.telemetry_file)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as f:
            f.write(json.dumps(record) + "\n")
