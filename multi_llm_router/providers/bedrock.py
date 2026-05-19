"""AWS Bedrock adapter (Anthropic models on Bedrock, EU-region preferred)."""
from __future__ import annotations

import asyncio
import json


async def call(model: str, messages: list[dict], system: str, max_tokens: int):
    import boto3

    def _sync_call():
        client = boto3.client("bedrock-runtime")
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "system": system or "You are a helpful assistant.",
            "messages": messages,
        }
        response = client.invoke_model(modelId=model, body=json.dumps(body))
        payload = json.loads(response["body"].read())
        text = "".join(b["text"] for b in payload["content"] if b.get("type") == "text")
        usage = payload.get("usage", {})
        return text, usage.get("input_tokens", 0), usage.get("output_tokens", 0)

    return await asyncio.to_thread(_sync_call)
