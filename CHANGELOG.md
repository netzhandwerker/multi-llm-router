# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.
Format orientiert sich an [Keep a Changelog](https://keepachangelog.com/de/),
Versionierung nach [SemVer](https://semver.org/lang/de/).

## [0.1.1] — 2026-05-19

### Hinzugefügt
- Echte Retry-Logik pro Anbieter mit Exponential Backoff + Jitter
- Klassifizierung von Fehlern in retry-würdig (429, 5xx, Timeouts) vs. sofort skippen (401, 403, 404)
- `retries`-Feld in `ChatResponse` mit Gesamtzahl der Retry-Versuche
- `retries`-Feld in Telemetrie-JSON-Log
- Neue Konfigurations-Parameter: `retry_base_delay`, `retry_max_delay`
- Tests für Failover-Verhalten (`tests/test_router_failover.py`):
  - Retry-Klassifizierung
  - Retry → Erfolg
  - Retries erschöpft → Fallback
  - Auth-Fehler → sofortiger Skip
  - Alle Anbieter versagen → `RouterError`
  - Nicht-konfigurierte Anbieter werden übersprungen

### Geändert
- README komplett auf Deutsch, ehrlicher Status-Block ergänzt
- README dokumentiert jetzt explizit was funktioniert und welche Grenzen bestehen
- "Production-grade" → "Aus produktivem Einsatz extrahiert, für regulierte Produktion mit Vorsicht"
- Version in `pyproject.toml` von `1.0.0` auf `0.1.1` korrigiert (war Tippfehler beim Initial-Commit)

### Bekannte Grenzen
- Kein Streaming, kein Tool-Calling, kein Structured Output
- Retry-Klassifizierung basiert auf String-Heuristik
- Kein OpenTelemetry-Export

## [0.1.0] — 2026-05-19

### Hinzugefügt
- Initialer Public Release
- Sequentielles Fallback zwischen vier Anbietern
- Task-Profile (code, vision, cheap, german, eu-only)
- Kosten-Schätzung pro Aufruf
- JSONL-Telemetrie-Log
