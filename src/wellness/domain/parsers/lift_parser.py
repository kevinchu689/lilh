from __future__ import annotations

import re

from wellness.domain.models import WorkoutSetCreate


LIFT_RE = re.compile(
    r"""
    ^\s*
    (?P<exercise>[A-Za-z][A-Za-z0-9 _-]*?)
    \s+
    (?P<sets>\d+)x(?P<reps>\d+)
    (?:\s*@\s*(?P<weight>\d+(?:\.\d+)?)\s*kg)?
    (?:\s+rir\s*(?P<rir>\d+))?
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)


def parse_lift_notation(raw_text: str) -> list[WorkoutSetCreate]:
    match = LIFT_RE.match(raw_text)
    if match is None:
        raise ValueError("Could not parse lift notation. Use: BenchPress 3x8 @60kg")

    exercise = match.group("exercise").strip()
    sets = int(match.group("sets"))
    reps = int(match.group("reps"))
    weight_kg = float(match.group("weight")) if match.group("weight") else None
    rir = int(match.group("rir")) if match.group("rir") else None

    return [
        WorkoutSetCreate(
            exercise=exercise,
            set_index=index,
            reps=reps,
            weight_kg=weight_kg,
            rir=rir,
        )
        for index in range(1, sets + 1)
    ]
