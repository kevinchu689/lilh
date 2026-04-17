# lilP Decision Log

## Template

### YYYY-MM-DD - Decision Title

- Context:
- Decision:
- Alternatives Considered:
- Tradeoff:
- Follow-up:

## Decisions

### 2026-04-16 - Single-user owner-only MVP first

- Context: the earliest product goal is private daily use by one person.
- Decision: keep a strict `OWNER_CHAT_ID` allowlist and defer multi-user support.
- Alternatives Considered: build a generalized user model from day one.
- Tradeoff: less flexibility now, much lower complexity and risk.
- Follow-up: revisit only after the daily loop is stable.

### 2026-04-16 - Long polling instead of webhook

- Context: the MVP runs on a personal machine with no public port exposure.
- Decision: use Telegram long polling only.
- Alternatives Considered: webhook with exposed endpoint.
- Tradeoff: simpler local operation, slightly less deployment flexibility.
- Follow-up: keep webhook out of scope until hosting changes.

### 2026-04-16 - Daily plan first, advanced media later

- Context: the product must become useful before it becomes feature-rich.
- Decision: prioritize `Profile + Goal + Whoop + Note + Today Plan`.
- Alternatives Considered: front-load photos, OCR, and richer body analysis.
- Tradeoff: fewer flashy inputs now, faster path to actual daily value.
- Follow-up: re-open advanced inputs after the daily loop proves useful.

### 2026-04-16 - Stale data should degrade confidence, not break the product

- Context: Whoop data may not be imported every day.
- Decision: the system should still generate a plan using freshness-aware conservative rules.
- Alternatives Considered: require same-day Whoop import for all planning.
- Tradeoff: lower precision on some days, much higher usability.
- Follow-up: add freshness scoring and confidence labels to outputs.
