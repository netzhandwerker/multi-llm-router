"""Hardcoded provider pricing. Update when providers change rates.

All values in USD per 1 million tokens.
Last verified: May 2026.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ModelPrice:
    input_per_million: float
    output_per_million: float


PRICING: dict[str, dict[str, ModelPrice]] = {
    "anthropic": {
        "claude-opus-4-7": ModelPrice(15.00, 75.00),
        "claude-sonnet-4-6": ModelPrice(3.00, 15.00),
        "claude-haiku-4-5": ModelPrice(0.25, 1.25),
    },
    "openai": {
        "gpt-4o": ModelPrice(2.50, 10.00),
        "gpt-4o-mini": ModelPrice(0.15, 0.60),
        "o1-preview": ModelPrice(15.00, 60.00),
    },
    "gemini": {
        "gemini-2.5-pro": ModelPrice(1.25, 5.00),
        "gemini-2.5-flash": ModelPrice(0.075, 0.30),
    },
    "bedrock": {
        # EU Frankfurt — same rates as direct Anthropic
        "eu.anthropic.claude-sonnet-4-20250514-v1:0": ModelPrice(3.00, 15.00),
        "eu.anthropic.claude-haiku-4-5-20250101-v1:0": ModelPrice(0.25, 1.25),
    },
}


def estimate_cost(provider: str, model: str, input_tokens: int, output_tokens: int) -> float:
    """Return cost in USD for a single request."""
    price = PRICING.get(provider, {}).get(model)
    if not price:
        return 0.0
    return (input_tokens * price.input_per_million + output_tokens * price.output_per_million) / 1_000_000
