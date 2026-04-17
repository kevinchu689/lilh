# Lilh Vision

## Product Summary

`Lilh` is an owner-only wellness operating system delivered through Telegram.
It should help the user make better day-of decisions about training, recovery, nutrition, and schedule while keeping sensitive data private by default.

## Target User

- Primary user: the owner only
- Usage mode: mobile-first, low-friction, async
- Environment: local-first MVP running on a personal computer

## Problem Statement

The user has health and performance data spread across wearable metrics, manual notes, workouts, nutrition logs, and schedule context.
Those inputs exist, but there is no single trusted system that can convert them into one actionable plan for today.

## North Star

Increase the percentage of days where the user completes the most important wellness actions that fit the user's real recovery state.

## Success Criteria

- The bot can produce one useful `Today Plan` each day.
- The plan uses current goals, recent data, and active context notes.
- The plan remains useful even when some inputs are stale or missing.
- The user trusts the output enough to use it in real life for at least 3 to 7 days.

## Product Roles

1. `Recorder`: captures food, workouts, notes, and schedule blocks.
2. `Interpreter`: turns Whoop and recent behavior into a readable status.
3. `Planner`: produces the smallest useful set of actions for today.
4. `Coach`: closes the loop through daily and weekly reflection.

## Design Principles

- Local-first for sensitive data
- Owner-only access
- Structured data before LLM inference
- Conservative guidance when data freshness is low
- Short outputs that are easy to act on

## Non-Goals For MVP

- Multi-user collaboration
- Medical diagnosis
- Fully automated wearable sync
- Real-time coaching every few minutes
- Photo and OCR-heavy workflows before the daily planning loop is stable
