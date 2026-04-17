from __future__ import annotations

from typing import Any

from wellness.domain.models import MealCreate


def insert_meal(connection: Any, meal: MealCreate) -> int:
    cursor = connection.execute(
        """
        INSERT INTO meals (
          user_id, eaten_at, meal_type, description, kcal, protein_g, carb_g,
          fat_g, fiber_g, source, photo_id, confidence, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            meal.user_id,
            meal.eaten_at,
            meal.meal_type,
            meal.description,
            meal.kcal,
            meal.protein_g,
            meal.carb_g,
            meal.fat_g,
            meal.fiber_g,
            meal.source,
            meal.photo_id,
            meal.confidence,
            meal.created_at,
        ),
    )
    connection.commit()
    return int(cursor.lastrowid)
