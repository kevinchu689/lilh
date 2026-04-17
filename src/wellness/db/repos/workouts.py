from __future__ import annotations

from typing import Any

from wellness.domain.models import WorkoutCreate


def insert_workout(connection: Any, workout: WorkoutCreate) -> int:
    cursor = connection.execute(
        """
        INSERT INTO workouts (user_id, started_at, ended_at, category, rpe, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            workout.user_id,
            workout.started_at,
            workout.ended_at,
            workout.category,
            workout.rpe,
            workout.notes,
            workout.created_at,
        ),
    )
    workout_id = int(cursor.lastrowid)

    for item in workout.sets:
        connection.execute(
            """
            INSERT INTO workout_sets (workout_id, exercise, set_index, reps, weight_kg, rir, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                workout_id,
                item.exercise,
                item.set_index,
                item.reps,
                item.weight_kg,
                item.rir,
                item.notes,
            ),
        )

    connection.commit()
    return workout_id
