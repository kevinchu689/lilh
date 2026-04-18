# Lilh Wellness Bot

Lilh is an owner-only Telegram wellness bot that turns your daily inputs into a practical `Today Plan`.

It is built for a single private user, runs with long polling, keeps sensitive inputs local-first, and focuses on one core loop:

1. collect your current state
2. decide whether today is a push / maintain / recover day
3. send you a short plan you can actually follow
4. use check-out data to adjust tomorrow

## Current Status

The project is already past the initial scaffold stage. The current build can:

- run locally as a private owner-only Telegram bot
- store structured profile, goal, note, check-in, and check-out data
- import Whoop `physiological_cycles` and `sleeps` CSV files
- score Whoop freshness and downgrade advice when data is stale
- generate a daily `Today Plan`
- send an automatic morning push and an evening check-out reminder
- schedule optional protein and sleep reminders from the active goal
- apply a goal priority model: `aesthetic > capability > body_size`

## Product Direction

Lilh is not meant to be a generic habit tracker. The product direction is:

- primary outcome: improve physique without making the system fragile
- secondary outcome: preserve useful performance
- tertiary outcome: avoid chasing size for its own sake

That priority order already affects the daily decision engine.

## What Works Today

### Daily Loop

- morning `Today Plan` push at `07:00`
- evening `check-out` prompt at `22:00`
- manual or backfilled `check_in` / `check_out`
- traffic-light style decision support inside `/today`

### Inputs

- profile and baseline data
- active goal and reminder plan
- manual notes with category and expiry window
- text food logging
- text lift logging
- training quality logging
- daily schedule blocks
- Whoop CSV import

### Decision Signals

- latest Whoop recovery, HRV, RHR, strain
- latest sleep totals and sleep performance
- Whoop freshness level `A / B / C / D`
- today check-in state
- previous night check-out
- goal priority model
- planned training days and training types

## Telegram Commands

| Command | Purpose |
| --- | --- |
| `/profile` | View or update your baseline profile |
| `/goal` | Update the active goal with key-value fields or natural language |
| `/goal_menu` | Guided goal setup with Telegram buttons |
| `/goals` | View current goal summary |
| `/note` | Add a temporary context note or list active notes |
| `/check_in` | Record today's state with a guided menu or manual text input |
| `/today` | Generate today's plan and decision summary |
| `/check_out` | Record completion, blocker, and recovery context for tonight |
| `/training_quality` | Score whether a completed session created useful stimulus or mostly fatigue |
| `/import_whoop` | Import Whoop CSV files using document upload or caption |
| `/food` | Log food in text form |
| `/lift` | Log a weight-training set pattern such as `BenchPress 3x8 @60kg` |
| `/block` | Add a schedule block |
| `/schedule` | Show today's schedule |
| `/menu` | Open the in-bot feature navigation menu |
| `/lock` `/unlock` | Lock or unlock sensitive interaction flow |
| `/panic` | Enter panic mode |

See [docs/menu-map.md](/Users/user/Documents/Playground/Lilh/docs/menu-map.md) for a visual menu map of the current product.

## Recommended Usage Pattern

### Morning

- import fresh Whoop files when you have them
- send `/check_in ...`
- read `/today`

### During the day

- log food with `/food`
- log lifting with `/lift`
- add context with `/note`
- add time blocks with `/block`

### Evening

- reply to the automatic check-out prompt
- or use `/check_out ...`
- if you trained, log session value with `/training_quality ...`

## Whoop Import Rules

Lilh is currently designed around two Whoop exports:

- `physiological_cycles`
- `sleeps`

Recommended upload pattern:

1. upload `physiological_cycles.csv` with caption `/import_whoop`
2. upload `sleeps.csv` with caption `/import_whoop`
3. run `/today`

Import behavior:

- both files merge into the same `whoop_daily` day-level record
- `physiological_cycles` drives freshness and readiness confidence
- `sleeps` fills sleep-specific fields
- advice becomes more conservative when only partial data is available

## Quick Start

```bash
cd /Users/user/Documents/Playground/Lilh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-mvp.txt
cp .env.example .env
PYTHONPATH=src python -m wellness.main
```

## Required Environment Variables

At minimum, fill these values in `.env`:

- `OWNER_CHAT_ID`
- `TELEGRAM_BOT_TOKEN`
- `SQLCIPHER_KEY`
- `GOCRYPTFS_PASSPHRASE`

Optional but supported:

- `ANTHROPIC_API_KEY`
- `WELLNESS_TIMEZONE`
- `WELLNESS_SESSION_PIN`

See [.env.example](/Users/user/Documents/Playground/Lilh/.env.example) for the full list.

## Development Commands

Run the bot:

```bash
cd /Users/user/Documents/Playground/Lilh
source .venv/bin/activate
PYTHONPATH=src python -m wellness.main
```

Run tests:

```bash
cd /Users/user/Documents/Playground/Lilh
source .venv/bin/activate
pytest
```

## Security Model

- owner-only access enforced by `OWNER_CHAT_ID`
- long polling only, no webhook endpoint
- local-first handling for sensitive inputs
- audit log written for important actions
- egress boundary isolated to the egress layer

## Current Limitations

- the local development machine currently uses sqlite fallback when SQLCipher is unavailable
- body photo flow, InBody import, and OCR are still placeholder handlers
- weekly review exists only as a basic scheduled summary, not the final coaching-style review
- recovery SOP logging is not implemented yet

## Project Layout

- [src/wellness](/Users/user/Documents/Playground/Lilh/src/wellness): application code
- [tests](/Users/user/Documents/Playground/Lilh/tests): automated tests
- [docs/SPEC.md](/Users/user/Documents/Playground/Lilh/docs/SPEC.md): original implementation spec
- [docs/backlog.md](/Users/user/Documents/Playground/Lilh/docs/backlog.md): current to-do list
- [deploy](/Users/user/Documents/Playground/Lilh/deploy): install and service templates
- [research](/Users/user/Documents/Playground/Lilh/research): research source placeholders and protocols

## Next Up

The next highest-value work is:

- recovery SOP logging
- stronger weekly review with parameter adjustment
- `/whoop_today` inspection command
- weekly modality allocation inside goal
- production-grade encrypted deployment on a Python 3.12-compatible host
