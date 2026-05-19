"""Anthropic adapter."""
from __future__ import annotations


async def call(model: str, messages: list[dict], system: str, max_tokens: int):
    import anthropic
    client = anthropic.AsyncAnthropic()
    response = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system or "You are a helpful assistant.",
        messages=messages,
    )
    text = "".join(b.text for b in response.content if hasattr(b, "text"))
    return text, response.usage.input_tokens, response.usage.output_tokens
