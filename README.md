# Lilh Wellness Bot

Owner-only wellness Telegram bot for private daily logging, local-first analysis, and tightly controlled outbound AI usage.

## Current Scope

This scaffold implements the Phase 0/1 foundation from the spec:

- isolated `Lilh/` project so the existing workspace remains untouched
- security-first settings and secrets loading
- SQLCipher-ready database connection and initial migration
- owner-only access guard and audit log plumbing
- text-first food, lift, and schedule handlers
- egress minimization boundary for future Claude analysis
- deployment, backup, and firewall templates
- baseline tests for access control, parsing, minimization, and append-only audit rules

Photo handling, OCR, Whoop import, and production Claude analysis are scaffolded but not fully wired yet.

## Quick Start

```bash
cd /Users/user/Documents/Playground/Lilh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-mvp.txt
cp .env.example .env
python3 -m wellness.main
```

For the full Phase 2/3 stack, install `requirements.txt` on a compatible Python 3.12 host after verifying that SQLCipher, MediaPipe, and PaddleOCR are supported in that environment.

## Project Layout

- `docs/SPEC.md`: condensed implementation spec
- `src/wellness/`: application package
- `tests/`: pytest suite
- `deploy/`: systemd, nftables, and install docs
- `scripts/`: backup and verification helpers

## Dependency Profiles

- `requirements-mvp.txt`: core packages needed for the owner-only Phase 1 bot
- `requirements.txt`: full stack target, including SQLCipher and local AI dependencies

## Security Notes

- The bot uses long polling only and does not expose a webhook.
- `OWNER_CHAT_ID` is enforced before any handler work.
- `anthropic` is isolated to the egress layer.
- The SQLCipher connection falls back to stdlib `sqlite3` only when SQLCipher is unavailable, which is acceptable for local development but not for production.
