"""Tests for the pricing module — these can run without API keys."""
from multi_llm_router.pricing import estimate_cost, PRICING


def test_anthropic_sonnet_pricing():
    # 1M input tokens at $3 + 1M output at $15 = $18
    cost = estimate_cost("anthropic", "claude-sonnet-4-6", 1_000_000, 1_000_000)
    assert abs(cost - 18.0) < 0.01


def test_unknown_model_returns_zero():
    cost = estimate_cost("anthropic", "claude-unknown-model", 1000, 1000)
    assert cost == 0.0


def test_all_providers_have_at_least_one_model():
    for provider, models in PRICING.items():
        assert len(models) >= 1, f"{provider} has no models"


def test_gemini_flash_is_cheap():
    # 1M in/out should be under $1 for Flash
    cost = estimate_cost("gemini", "gemini-2.5-flash", 1_000_000, 1_000_000)
    assert cost < 1.0
