from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal


Outcome = Literal["ok", "denied", "error"]


def append_audit_entry(
    connection: Any,
    *,
    action: str,
    outcome: Outcome,
    actor_chat_id: int | None,
    target: str | None = None,
    detail: str | None = None,
    ts: int | None = None,
) -> int:
    timestamp = ts or int(datetime.now(tz=timezone.utc).timestamp())
    cursor = connection.execute(
        """
        INSERT INTO audit_log (ts, actor_chat_id, action, target, outcome, detail)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (timestamp, actor_chat_id, action, target, outcome, detail),
    )
    connection.commit()
    return int(cursor.lastrowid)
