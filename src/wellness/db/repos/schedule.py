from __future__ import annotations

from typing import Any

from wellness.domain.models import ScheduleEventCreate


def insert_schedule_event(connection: Any, event: ScheduleEventCreate) -> int:
    cursor = connection.execute(
        """
        INSERT INTO schedule_events (user_id, start_ts, end_ts, category, label, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            event.user_id,
            event.start_ts,
            event.end_ts,
            event.category,
            event.label,
            event.created_at,
        ),
    )
    connection.commit()
    return int(cursor.lastrowid)


def list_schedule_events(connection: Any, *, user_id: int, start_ts: int, end_ts: int) -> list[Any]:
    rows = connection.execute(
        """
        SELECT id, start_ts, end_ts, category, label
        FROM schedule_events
        WHERE user_id = ? AND start_ts >= ? AND start_ts < ?
        ORDER BY start_ts ASC
        """,
        (user_id, start_ts, end_ts),
    ).fetchall()
    return list(rows)
