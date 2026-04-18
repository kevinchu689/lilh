# Lilh To Do List

This file tracks the real product state of the bot, not the original scaffold plan.

## Done

| ID | Item | Status | Notes |
| --- | --- | --- | --- |
| D-01 | Owner-only Telegram bot foundation | Done | Long polling, guard, audit log, local project repo |
| D-02 | Profile command flow | Done | Structured profile storage and retrieval |
| D-03 | Goal command flow | Done | Supports key-value input and natural language |
| D-04 | Goal setup menu | Done | Telegram button-based goal wizard |
| D-05 | Goal priority model | Done | `aesthetic > capability > body_size` is stored and used by `/today` |
| D-06 | Notes with expiry windows | Done | `/note` supports category, tags, and duration |
| D-07 | Daily check-in | Done | `/check_in` captures weight, sleep, fatigue, stress, soreness, and training context |
| D-08 | Menu-style check-in flow | Done | Guided button flow with optional text entry for weight and notes |
| D-09 | Traffic-light daily decision layer | Done | `/today` uses Whoop, check-in, check-out, goal priority, and stale-data fallback |
| D-10 | End-of-day check-out | Done | Manual entry, nightly prompt, and next-day backfill path |
| D-11 | Today Plan generator | Done | Manual `/today` plus automatic morning push |
| D-12 | Goal-based reminders | Done | Protein and sleep reminders supported; training reminders can be disabled |
| D-13 | Whoop import MVP | Done | Supports `physiological_cycles` and `sleeps`, merges by day |
| D-14 | Whoop freshness scoring | Done | Confidence tiers affect decision conservatism |
| D-15 | Basic logging commands | Done | `/food`, `/lift`, `/block`, `/schedule` available |
| D-16 | Training quality logging | Done | `/training_quality` records stimulus vs fatigue cost and feeds `/today` carryover |
| D-17 | In-bot menu navigation | Done | `/menu` shows feature categories with inline button navigation |
| D-18 | GitHub repo setup | Done | `Lilh` is its own repo and pushed to GitHub |

## Now

| ID | Item | Priority | Status | Notes |
| --- | --- | --- | --- | --- |
| N-01 | Add recovery SOP logging | P0 | Todo | Track walking, mobility, breathing, heat, and recovery sessions |
| N-02 | Upgrade weekly review to coaching review | P0 | Todo | One weekly summary plus next-week adjustment recommendation |
| N-03 | Add `/whoop_today` inspection command | P1 | Todo | Fast sanity check for merged Whoop fields after import |
| N-04 | Let goal store weekly modality allocation | P1 | Todo | Example: lifting 2, cardio 1, wing chun 2 |
| N-05 | Use training quality in weekly review | P1 | Todo | Summarize what created useful stimulus vs wasted fatigue |

## Later

| ID | Item | Priority | Status | Notes |
| --- | --- | --- | --- | --- |
| L-01 | InBody structured import | P1 | Todo | Manual entry first, OCR later |
| L-02 | Body photo workflow | P1 | Todo | Blur face, strip EXIF, encrypt storage |
| L-03 | Research-grounded decision layer | P1 | Todo | Curated protocols first, retrieval later |
| L-04 | Suggestion usefulness feedback | P2 | Todo | Helpful / not helpful loop |
| L-05 | Lightweight dashboard or digest | P2 | Todo | Human-readable weekly progress view |
| L-06 | Long-term hosting migration | P2 | Todo | Mini PC, NAS, or Raspberry Pi hardening |
| L-07 | Production SQLCipher deployment | P2 | Todo | Remove sqlite fallback from real deployment path |

## Parking Lot

| ID | Item | Status | Notes |
| --- | --- | --- | --- |
| P-01 | Whoop workouts import | Parked | Not urgent while manual `/lift` is the source of truth |
| P-02 | Whoop journal entries import | Parked | Low-value input for current workflow |
| P-03 | Frequent daytime nudges | Parked | Explicitly not a priority; avoid reminder spam |

## Status Legend

- `Todo`: not started
- `Doing`: actively being implemented
- `Done`: implemented and verified
- `Parked`: intentionally deferred
