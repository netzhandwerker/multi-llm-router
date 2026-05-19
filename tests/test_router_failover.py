"""Tests for retry + failover behavior."""
from __future__ import annotations

import asyncio
import os
from unittest.mock import patch

import pytest

from multi_llm_router.router import Router, RouterError, _is_retryable


# ---- _is_retryable classification ----

def test_retryable_classifies_timeout():
    assert _is_retryable(asyncio.TimeoutError()) is True


def test_retryable_classifies_rate_limit():
    assert _is_retryable(Exception("HTTP 429 rate_limit_exceeded")) is True


def test_retryable_classifies_5xx():
    assert _is_retryable(Exception("HTTP 503 service unavailable")) is True


def test_retryable_skips_auth_errors():
    assert _is_retryable(Exception("HTTP 401 invalid api key")) is False


def test_retryable_skips_403():
    assert _is_retryable(Exception("HTTP 403 forbidden")) is False


def test_retryable_default_skip_on_unknown():
    # Unknown errors should NOT burn retries — fall back instead.
    assert _is_retryable(ValueError("schema mismatch")) is False


# ---- Router behavior ----

class _FakeProviderRegistry:
    """Holds call counts + outcomes per provider, injected into Router via patch."""

    def __init__(self) -> None:
        self.calls: dict[str, int] = {"anthropic": 0, "openai": 0, "gemini": 0, "bedrock": 0}
        self.outcomes: dict[str, list] = {"anthropic": [], "openai": [], "gemini": [], "bedrock": []}

    def schedule(self, provider: str, outcomes: list) -> None:
        """Outcomes: list of either Exception instances or tuples (text, in_tokens, out_tokens)."""
        self.outcomes[provider] = outcomes

    async def fake_call(self, provider: str, model: str, messages, system, max_tokens):
        self.calls[provider] += 1
        idx = self.calls[provider] - 1
        try:
            outcome = self.outcomes[provider][idx]
        except IndexError:
            outcome = Exception(f"no scheduled outcome for {provider} call {idx}")
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _make_router(registry: _FakeProviderRegistry, **kwargs) -> Router:
    """Router with fake _call_provider and all providers marked configured."""
    router = Router(
        preference=["anthropic", "openai", "gemini"],
        max_retries_per_provider=kwargs.pop("max_retries_per_provider", 2),
        retry_base_delay=0.0,  # no sleep in tests
        retry_max_delay=0.0,
        timeout_seconds=5.0,
        **kwargs,
    )
    router._call_provider = registry.fake_call  # type: ignore[assignment]
    router._provider_configured = lambda p: True  # type: ignore[assignment]
    return router


@pytest.mark.asyncio
async def test_first_provider_succeeds_no_fallback():
    reg = _FakeProviderRegistry()
    reg.schedule("anthropic", [("hello", 5, 2)])
    router = _make_router(reg)

    resp = await router.chat([{"role": "user", "content": "hi"}])

    assert resp.text == "hello"
    assert resp.provider == "anthropic"
    assert resp.fallback_from == []
    assert resp.retries == 0
    assert reg.calls["anthropic"] == 1
    assert reg.calls["openai"] == 0


@pytest.mark.asyncio
async def test_retry_on_rate_limit_then_succeeds():
    reg = _FakeProviderRegistry()
    reg.schedule("anthropic", [
        Exception("HTTP 429 rate limit"),
        ("recovered", 10, 3),
    ])
    router = _make_router(reg)

    resp = await router.chat([{"role": "user", "content": "hi"}])

    assert resp.text == "recovered"
    assert resp.provider == "anthropic"
    assert resp.retries == 1
    assert reg.calls["anthropic"] == 2
    assert reg.calls["openai"] == 0


@pytest.mark.asyncio
async def test_exhausts_retries_then_falls_back():
    reg = _FakeProviderRegistry()
    # 3 failures (initial + 2 retries) → fall back
    reg.schedule("anthropic", [
        Exception("HTTP 503 service unavailable"),
        Exception("HTTP 503 service unavailable"),
        Exception("HTTP 503 service unavailable"),
    ])
    reg.schedule("openai", [("from openai", 7, 4)])
    router = _make_router(reg, max_retries_per_provider=2)

    resp = await router.chat([{"role": "user", "content": "hi"}])

    assert resp.provider == "openai"
    assert resp.fallback_from == ["anthropic"]
    assert reg.calls["anthropic"] == 3  # 1 initial + 2 retries
    assert reg.calls["openai"] == 1


@pytest.mark.asyncio
async def test_auth_error_skips_retries_immediate_fallback():
    reg = _FakeProviderRegistry()
    reg.schedule("anthropic", [Exception("HTTP 401 invalid api key")])
    reg.schedule("openai", [("from openai", 7, 4)])
    router = _make_router(reg, max_retries_per_provider=5)

    resp = await router.chat([{"role": "user", "content": "hi"}])

    assert resp.provider == "openai"
    assert reg.calls["anthropic"] == 1  # no retries
    assert reg.calls["openai"] == 1


@pytest.mark.asyncio
async def test_all_providers_fail_raises_routererror():
    reg = _FakeProviderRegistry()
    for p in ("anthropic", "openai", "gemini"):
        reg.schedule(p, [Exception("HTTP 500"), Exception("HTTP 500"), Exception("HTTP 500")])
    router = _make_router(reg, max_retries_per_provider=2)

    with pytest.raises(RouterError) as exc_info:
        await router.chat([{"role": "user", "content": "hi"}])

    assert "anthropic" in str(exc_info.value)
    assert "openai" in str(exc_info.value)
    assert "gemini" in str(exc_info.value)


@pytest.mark.asyncio
async def test_unconfigured_providers_are_skipped():
    reg = _FakeProviderRegistry()
    reg.schedule("openai", [("ok", 1, 1)])
    router = Router(
        preference=["anthropic", "openai"],
        max_retries_per_provider=0,
        retry_base_delay=0.0,
    )
    router._call_provider = reg.fake_call  # type: ignore[assignment]
    # Only openai is "configured"
    router._provider_configured = lambda p: p == "openai"  # type: ignore[assignment]

    resp = await router.chat([{"role": "user", "content": "hi"}])

    assert resp.provider == "openai"
    assert reg.calls["anthropic"] == 0
