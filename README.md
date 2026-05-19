# multi-llm-router

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](#)

Production-grade router for **Anthropic Claude, OpenAI, Google Gemini, and AWS Bedrock** with automatic failover, cost tracking per request, and pluggable provider preferences.

Pick one provider per call (or let the router pick). Get telemetry whether you wanted it or not. Switch from US-API to EU-Bedrock without rewriting your app.

## The problem

LLM apps in production drift into three problems:

1. **Vendor lock-in.** All your code calls `anthropic.messages.create(...)` directly. Switching to OpenAI means rewriting every prompt.
2. **No cost visibility.** Your bill goes up but you don't know which feature spent what.
3. **Outages.** When Anthropic has an incident, your whole product is down. When OpenAI 429s you at 3 AM, no fallback.

## What this does

```
                  ┌──────────────┐
   your_app  ────▶│    Router    │
                  └──────┬───────┘
                         │
        ┌────────────────┼────────────────┬───────────────┐
        │                │                │               │
   ┌────▼─────┐    ┌─────▼──────┐  ┌──────▼─────┐  ┌──────▼─────┐
   │Anthropic │    │   Gemini   │  │   OpenAI   │  │  Bedrock   │
   │  (US)    │    │  (Google)  │  │   (US)     │  │  (EU)      │
   └──────────┘    └────────────┘  └────────────┘  └────────────┘
        │                │                │               │
        └────────────────┴────────┬───────┴───────────────┘
                                  │
                          ┌───────▼────────┐
                          │   Telemetry    │
                          │   JSON log     │
                          └────────────────┘
```

You write provider-agnostic code:

```python
from multi_llm_router import Router

router = Router(preference=["anthropic", "bedrock", "gemini"])
reply = await router.chat([{"role": "user", "content": "Hello"}])
```

The router:
1. Tries Anthropic first
2. On failure (HTTP 5xx, rate limit, timeout) falls back to Bedrock
3. On second failure, falls back to Gemini
4. Logs cost in EUR/USD, latency, provider, model, and token counts to JSON

## Quickstart

```bash
pip install multi-llm-router
```

```python
import asyncio
from multi_llm_router import Router

async def main():
    router = Router()
    response = await router.chat(
        messages=[{"role": "user", "content": "What is 2 + 2?"}],
        system="You are a helpful assistant.",
    )
    print(response.text)
    print(f"Cost: ${response.cost_usd:.4f} via {response.provider}")

asyncio.run(main())
```

Output:
```
4.
Cost: $0.0012 via anthropic
```

## Configuration

By environment variables — pick the providers you actually have keys for:

```bash
ANTHROPIC_API_KEY=sk-ant-...
GEMINI_API_KEY=...
OPENAI_API_KEY=sk-...
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=eu-central-1   # for Bedrock Frankfurt
```

Or programmatically:

```python
router = Router(
    preference=["bedrock", "anthropic"],    # Bedrock first for EU residency
    anthropic_model="claude-sonnet-4-6",
    bedrock_model="eu.anthropic.claude-sonnet-4-20250514-v1:0",
    max_retries_per_provider=2,
    timeout_seconds=30,
    telemetry_file="./llm-costs.jsonl",
)
```

## Per-task routing

Different providers shine at different tasks. Route accordingly:

```python
router = Router()

# Coding — Claude
code = await router.chat(messages=[...], task="code")

# Vision — Gemini
caption = await router.chat(messages=[...], task="vision")

# Cheap classification — Gemini Flash or GPT-4o-mini
label = await router.chat(messages=[...], task="cheap")
```

Task profiles in `multi_llm_router/profiles.py` are customizable.

## Cost tracking

Every call emits a line to the telemetry file (JSONL):

```json
{"ts": "2026-05-19T15:23:00Z", "provider": "anthropic", "model": "claude-sonnet-4-6", "input_tokens": 142, "output_tokens": 88, "cost_usd": 0.00132, "latency_ms": 1840, "task": null, "fallback_from": null}
```

Pipe into your dashboard of choice:

```bash
tail -f llm-costs.jsonl | jq -c '{provider, cost_usd}'
```

Or aggregate daily:

```bash
jq -s 'group_by(.provider) | map({provider: .[0].provider, total: map(.cost_usd) | add})' llm-costs.jsonl
```

## Pricing reference (May 2026)

Hardcoded rates per provider/model in `multi_llm_router/pricing.py`. Update them when the providers do.

| Provider | Model | Input ($/M) | Output ($/M) |
|---|---|---|---|
| anthropic | claude-sonnet-4-6 | $3.00 | $15.00 |
| anthropic | claude-haiku-4-5 | $0.25 | $1.25 |
| anthropic | claude-opus-4-7 | $15.00 | $75.00 |
| openai | gpt-4o | $2.50 | $10.00 |
| openai | gpt-4o-mini | $0.15 | $0.60 |
| gemini | gemini-2.5-flash | $0.075 | $0.30 |
| bedrock | claude-sonnet-4 (eu-central-1) | $3.00 | $15.00 |

## Failover behavior

```python
router = Router(
    preference=["anthropic", "bedrock", "gemini"],
    max_retries_per_provider=2,
)
```

Failure conditions that trigger fallback:
- HTTP 5xx
- HTTP 429 (rate limit) after retries exhausted
- Network timeout
- Empty response

The provider that succeeded is recorded as `fallback_from=<previous_provider>` in telemetry, so you can spot reliability problems.

## What this is not

- **Not a prompt library** — write your own prompts
- **Not a fine-tuning framework** — use providers' own tools
- **Not a streaming layer** for now (v2 roadmap)
- **Not free** — you pay each provider directly

## Architecture decisions

- **Async only.** Sync wrappers exist but async is canonical. LLM calls are slow; sync just wastes connections.
- **No prompt caching across providers.** Each provider's caching is incompatible; we don't pretend otherwise.
- **JSONL telemetry, not OpenTelemetry.** Easier to grep, easier to script. OTel can be a thin wrapper on top.
- **Hardcoded pricing.** Yes, you'll forget to update it. The library prints a warning if any model is older than 6 months.

## License

MIT.

## Author

Built by [Daniel Wesseling](https://github.com/danielwesseling) at [Die Netzhandwerker](https://netzhandwerker.de). In production use behind FINN (chatbot) and Robert (voice agent prototype).
