# Lilh Menu Map

This file gives a visual overview of the current bot surface area.

## Main Menu Map

```mermaid
flowchart TD
    root["Lilh Bot"] --> daily["Daily Core"]
    root --> setup["Setup & Goals"]
    root --> logging["Daily Logging"]
    root --> imports["Imports"]
    root --> planning["Planning & Review"]
    root --> security["Security"]
    root --> future["Placeholder / Future"]

    setup --> profile["/profile"]
    setup --> goal["/goal"]
    setup --> goalmenu["/goal_menu"]
    setup --> goals["/goals"]

    logging --> note["/note"]
    logging --> checkin["/check_in"]
    logging --> checkout["/check_out"]
    logging --> tq["/training_quality"]
    logging --> food["/food"]
    logging --> lift["/lift"]
    logging --> block["/block"]
    logging --> schedule["/schedule"]

    imports --> whoop["/import_whoop"]

    planning --> today["/today"]
    planning --> analyze["/analyze"]

    security --> lock["/lock"]
    security --> unlock["/unlock"]
    security --> panic["/panic"]

    future --> body["/body"]
    future --> inbody["/inbody"]
    future --> workout["/workout"]
```

## Daily Core Loop

```mermaid
flowchart LR
    morning["Morning"] --> ci["/check_in"]
    morning --> whoop["/import_whoop<br/>physiological_cycles + sleeps"]
    ci --> today["/today or 07:00 push"]
    whoop --> today
    note["/note"] --> today
    goal["/goal / /goal_menu"] --> today
    today --> day["Daytime execution"]
    day --> food["/food"]
    day --> lift["/lift"]
    day --> tq["/training_quality"]
    day --> block["/block"]
    day --> checkout["22:00 prompt or /check_out"]
    checkout --> next["Next day's Today Plan"]
    tq --> next
```

## What Each Area Means

### Setup & Goals

- `/profile`: your baseline body data and general defaults
- `/goal`: update the active goal through text or structured fields
- `/goal_menu`: guided button-based goal setup
- `/goals`: view the current goal summary

### Daily Logging

- `/check_in`: today's state, now available as a guided menu or manual input
- `/check_out`: nightly completion and blocker review
- `/training_quality`: whether a completed session created useful stimulus or mostly fatigue
- `/note`: temporary context such as fatigue, soreness, schedule pressure, social eating, or pain
- `/food`, `/lift`, `/block`, `/schedule`: practical daily logs

### Imports

- `/import_whoop`: import `physiological_cycles` and `sleeps`
- current planner uses a merged day-level Whoop view

### Planning & Review

- `/today`: the current daily decision engine
- `/analyze`: higher-level analysis entry point

### Security

- `/lock`, `/unlock`, `/panic`: sensitive control flow

### Placeholder / Future

- `/body`: body photo workflow placeholder
- `/inbody`: InBody import placeholder
- `/workout`: currently points users to `/lift`

## Recommended Product Grouping

If you want to think about the bot like a PM instead of a command list, the cleanest grouping is:

1. `Setup`
   [ /profile, /goal, /goal_menu, /goals ]
2. `Daily State`
   [ /check_in, /note, /import_whoop, /today ]
3. `Execution`
   [ /food, /lift, /training_quality, /block, /schedule ]
4. `Close The Loop`
   [ /check_out ]
5. `Safety`
   [ /lock, /unlock, /panic ]

## Current `/menu`

The bot now has a Telegram `/menu` command that exposes these categories as inline buttons:

- Daily Core
- Setup & Goals
- Logging
- Imports
- Security

This document is the static product map, while `/menu` is the in-bot navigation layer.
