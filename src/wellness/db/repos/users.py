from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def get_or_create_user(connection: Any, *, telegram_id: int, display_name: str | None = None) -> int:
    row = connection.execute(
        "SELECT id FROM users WHERE telegram_id = ?",
        (telegram_id,),
    ).fetchone()
    if row is not None:
        return int(row["id"])

    created_at = int(datetime.now(tz=timezone.utc).timestamp())
    cursor = connection.execute(
        """
        INSERT INTO users (telegram_id, display_name, created_at)
        VALUES (?, ?, ?)
        """,
        (telegram_id, display_name, created_at),
    )
    connection.commit()
    return int(cursor.lastrowid)
