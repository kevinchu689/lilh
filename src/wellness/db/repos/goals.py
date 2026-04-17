from __future__ import annotations

from typing import Any


def list_active_goals(connection: Any, *, user_id: int) -> list[Any]:
    rows = connection.execute(
        """
        SELECT metric, target_value, direction, deadline
        FROM goals
        WHERE user_id = ? AND active = 1
        ORDER BY created_at ASC
        """,
        (user_id,),
    ).fetchall()
    return list(rows)
