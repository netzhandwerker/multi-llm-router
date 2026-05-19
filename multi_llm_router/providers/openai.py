"""OpenAI adapter."""
from __future__ import annotations


async def call(model: str, messages: list[dict], system: str, max_tokens: int):
    from openai import AsyncOpenAI
    client = AsyncOpenAI()
    api_messages = []
    if system:
        api_messages.append({"role": "system", "content": system})
    api_messages.extend(messages)
    response = await client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=api_messages,
    )
    return (
        response.choices[0].message.content,
        response.usage.prompt_tokens,
        response.usage.completion_tokens,
    )
