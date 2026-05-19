"""Gemini adapter."""
from __future__ import annotations

import asyncio


async def call(model: str, messages: list[dict], system: str, max_tokens: int):
    from google import genai
    from google.genai import types

    def _sync_call():
        client = genai.Client()
        # Gemini wants a flat conversation; map roles
        contents = []
        for m in messages:
            role = "user" if m["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})

        config = types.GenerateContentConfig(
            system_instruction=system or None,
            max_output_tokens=max_tokens,
        )
        return client.models.generate_content(model=model, contents=contents, config=config)

    response = await asyncio.to_thread(_sync_call)
    text = response.text or ""
    usage = response.usage_metadata
    return text, getattr(usage, "prompt_token_count", 0), getattr(usage, "candidates_token_count", 0)
