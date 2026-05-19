"""Task-specific routing profiles.

Override per Router instance with `task_profiles=` parameter.
"""
from __future__ import annotations

DEFAULT_PROFILES: dict[str, list[str]] = {
    # General-purpose chat
    None: ["anthropic", "bedrock", "openai", "gemini"],

    # Coding — Claude shines here
    "code": ["anthropic", "bedrock", "openai"],

    # Vision — Gemini has best price/quality on multimodal
    "vision": ["gemini", "anthropic", "openai"],

    # Cheap, high-volume classification
    "cheap": ["gemini", "openai"],  # gemini-flash and gpt-4o-mini

    # German B2B content with strict accuracy
    "german": ["anthropic", "bedrock"],

    # EU data residency required (GDPR / DSGVO)
    "eu-only": ["bedrock"],
}

DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "claude-sonnet-4-6",
    "openai": "gpt-4o",
    "gemini": "gemini-2.5-flash",
    "bedrock": "eu.anthropic.claude-sonnet-4-20250514-v1:0",
}

CHEAP_MODELS: dict[str, str] = {
    "anthropic": "claude-haiku-4-5",
    "openai": "gpt-4o-mini",
    "gemini": "gemini-2.5-flash",
    "bedrock": "eu.anthropic.claude-haiku-4-5-20250101-v1:0",
}
