# multi-llm-router

[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](#)

Anbieter-Router für **Anthropic Claude, OpenAI, Google Gemini und AWS Bedrock** mit Failover, Retry-Logik und Kosten-Telemetrie pro Request.

Ein Provider pro Aufruf — oder den Router wählen lassen. Telemetrie immer dabei. Wechsel von US-API zu EU-Bedrock ohne App-Umbau.

## Status

v0.1.1. Aus produktivem Einsatz unter [netzhandwerker.de](https://netzhandwerker.de) extrahiert.
Für regulierte Produktion ohne eigene Prüfung nicht empfohlen.

## Was funktioniert

- Sequentielles Fallback zwischen vier Anbietern (Anthropic, OpenAI, Gemini, Bedrock)
- Retry pro Anbieter bei transienten Fehlern (HTTP 429, 5xx, Timeouts) mit Exponential Backoff + Jitter
- Auth-Fehler (401, 403) überspringen Retries und fallen sofort zum nächsten Anbieter
- Task-Profile (`code`, `vision`, `cheap`, `german`, `eu-only`)
- Kosten-Schätzung pro Aufruf in USD
- JSONL-Telemetrie-Log mit Anbieter, Modell, Tokens, Latenz, Retries, Fallback-Pfad
- Async-First (`asyncio`)

## Bekannte Grenzen

- Kein Streaming (`stream=true`) — kommt in v0.2
- Kein Tool-Calling / Function-Calling — kommt in v0.2
- Kein Structured Output (JSON-Mode) — kommt in v0.3
- Retry-Klassifizierung basiert auf String-Heuristik der Fehlermeldung, nicht auf provider-spezifischen Exception-Klassen — kann bei exotischen Fehlern danebenliegen
- Kein OpenTelemetry-Export — nur lokale JSONL
- Bedrock-Adapter nur für Anthropic-Modelle auf Bedrock getestet (Claude über AWS), nicht für andere Bedrock-Modelle

## Das Problem

LLM-Apps in Produktion driften in drei Probleme:

1. **Vendor-Lock-in.** Code ruft `anthropic.messages.create(...)` direkt. Wechsel zu OpenAI = jeden Prompt umschreiben.
2. **Keine Kosten-Sichtbarkeit.** Rechnung steigt, aber unklar welches Feature was kostet.
3. **Ausfälle.** Wenn Anthropic einen Incident hat, ist das gesamte Produkt offline. OpenAI gibt um 03:00 Uhr 429 zurück — kein Fallback.

## Was der Router macht

```
                  ┌──────────────┐
   deine_app ────▶│    Router    │
                  └──────┬───────┘
                         │ retry + fallback
        ┌────────────────┼────────────────┬───────────────┐
        │                │                │               │
   ┌────▼─────┐    ┌─────▼──────┐  ┌──────▼─────┐  ┌──────▼─────┐
   │Anthropic │    │   Gemini   │  │   OpenAI   │  │  Bedrock   │
   │  (US)    │    │  (Google)  │  │   (US)     │  │  (EU)      │
   └──────────┘    └────────────┘  └────────────┘  └────────────┘
                                  │
                          ┌───────▼────────┐
                          │   Telemetrie   │
                          │   JSON-Log     │
                          └────────────────┘
```

Du schreibst Anbieter-agnostischen Code:

```python
from multi_llm_router import Router

router = Router(preference=["anthropic", "bedrock", "gemini"])
reply = await router.chat([{"role": "user", "content": "Hallo"}])
```

Was der Router macht:
1. Anthropic versuchen
2. Bei transientem Fehler (429, 5xx, Timeout) bis zu zweimal retryen mit Exponential Backoff (0,5s → 1s → 2s, jeweils ±20 % Jitter)
3. Bei dauerhaftem Fehler oder Auth-Problem auf Bedrock fallen
4. Bei zweitem Ausfall auf Gemini
5. Latenz, Kosten, Tokens, Anbieter und Retry-Anzahl als JSON loggen

## Schnellstart

```bash
pip install multi-llm-router
```

```python
import asyncio
from multi_llm_router import Router

async def main():
    router = Router()
    response = await router.chat(
        messages=[{"role": "user", "content": "Was ist 2 + 2?"}],
        system="Du bist ein hilfreicher Assistent.",
    )
    print(response.text)
    print(f"Kosten: ${response.cost_usd:.4f} via {response.provider}")
    print(f"Retries: {response.retries}, Fallback-Pfad: {response.fallback_from}")

asyncio.run(main())
```

## Konfiguration

Per Umgebungsvariablen — nur die Anbieter, für die du Keys hast:

```bash
ANTHROPIC_API_KEY=sk-ant-...
GEMINI_API_KEY=...
OPENAI_API_KEY=sk-...
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=eu-central-1   # für Bedrock Frankfurt
```

Oder programmatisch:

```python
router = Router(
    preference=["bedrock", "anthropic"],    # Bedrock zuerst für EU-Residency
    max_retries_per_provider=2,             # bis zu 2 Retries vor Fallback
    retry_base_delay=0.5,                   # erste Wartezeit in Sekunden
    retry_max_delay=8.0,                    # Obergrenze pro Retry
    timeout_seconds=30.0,                   # Timeout pro Versuch
    telemetry_file="/var/log/llm-router.jsonl",
)
```

## Retry-Logik im Detail

Bei jedem Anbieter wird der Aufruf bis zu `max_retries_per_provider + 1` Mal versucht (Standard: 3 Versuche insgesamt). Retryen passiert nur bei transienten Fehlern:

**Retry-würdig** (Heuristik per String-Match auf Exception):
- HTTP 429 (Rate Limit)
- HTTP 5xx (Server-Fehler)
- `asyncio.TimeoutError`
- Connection-Resets, "service unavailable", "overloaded"

**Sofort skippen** (kein Retry, gleich zum nächsten Anbieter):
- HTTP 401, 403, 404
- "invalid api key", "unauthorized", "forbidden"

**Unbekannte Fehler:** Standard ist *nicht retryen*. Lieber zum nächsten Anbieter fallen als Retries auf etwas Kaputtes verschwenden.

Exponential Backoff: `base_delay × 2^attempt`, gecappt bei `max_delay`, mit ±20 % Jitter um Retry-Bursts zu entzerren.

## Task-Profile

```python
# Code-spezifisch
await router.chat(messages, task="code")          # anthropic → bedrock → openai

# Vision/Multimodal
await router.chat(messages, task="vision")        # gemini → anthropic → openai

# Günstige Klassifizierung
await router.chat(messages, task="cheap")         # gemini-flash → gpt-4o-mini

# Deutsch-spezifisch
await router.chat(messages, task="german")        # anthropic → bedrock

# EU-Datenresidenz erforderlich (DSGVO)
await router.chat(messages, task="eu-only")       # nur bedrock
```

## Tests

```bash
pip install -e .[all]
pip install pytest pytest-asyncio
pytest
```

Tests decken ab:
- Retry-Klassifizierung (`_is_retryable`)
- Erfolg ohne Fallback
- Retry → Erfolg
- Retries erschöpft → Fallback
- Auth-Fehler → sofortiger Fallback ohne Retry
- Alle Anbieter versagen → `RouterError`
- Nicht-konfigurierte Anbieter werden übersprungen

## Roadmap

- **v0.2:** Streaming, Tool-Calling, provider-spezifische Exception-Klassen (statt String-Heuristik)
- **v0.3:** Structured Output (JSON-Mode), OpenTelemetry-Export
- **v0.4:** Per-Request-Budget-Limits, Soft-Quotas

## Lizenz

MIT. Siehe `LICENSE`.

## Autor

[Daniel Wesseling](https://github.com/danielwesseling) · [Die Netzhandwerker](https://netzhandwerker.de) · daniel@netzhandwerker.de
