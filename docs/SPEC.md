# Personal Wellness Telegram Bot

## Purpose

`lilP` is a private, owner-only Telegram bot for logging food, workouts, schedule blocks, body composition, and wearable summaries while keeping sensitive media local.

## Non-Negotiable Constraints

- single-user MVP with strict `OWNER_CHAT_ID` enforcement
- local development and deployment first, no webhook or inbound port exposure
- photos, OCR text, and raw CSV stay local
- only de-identified structured summaries may leave the machine
- SQLCipher database, encrypted photo storage, and append-only audit trail

## Implemented in This Scaffold

- project structure and dependency metadata
- secure settings and secrets loading
- SQLCipher-ready schema and initialization
- owner guard and audit helpers
- text-first `/food`, `/lift`, `/block`, `/schedule`, and `/analyze` command plumbing
- egress minimizer with allowlist semantics and PII rejection
- tests for guard, parser, minimizer, egress isolation, and audit immutability

## Deferred Follow-Up

- face blur, EXIF stripping, and encrypted body photo workflows
- Whoop CSV upload handling
- InBody OCR pipeline
- Claude weekly analysis delivery with production prompts
- `/panic`, `/lock`, `/unlock` hardening flow and backup restore drills

## Architecture Summary

1. Telegram long-polling receives commands from the owner only.
2. Handlers validate and normalize input with pydantic models.
3. Repositories persist records into SQLCipher tables and append audit entries.
4. Local-only modules handle sensitive media and untrusted OCR text.
5. `EgressGateway` performs final minimization and is the only code path allowed to import `anthropic`.

## Recommended Next Milestones

1. Install dependencies and verify local polling works.
2. Generate a hash-pinned `requirements.txt` on the target machine.
3. Wire encrypted photo storage and face blur.
4. Add Whoop and InBody import flows.
5. Turn on weekly Claude analysis after local data collection is stable.
