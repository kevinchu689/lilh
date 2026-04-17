from __future__ import annotations

from typing import Any

from wellness.db.repos.goals import list_active_goals
from wellness.handlers.common import ensure_user_id, get_connection
from wellness.handlers.guard import owner_only


@owner_only("goals.list")
async def handle_goals_command(update: Any, context: Any) -> None:
    rows = list_active_goals(get_connection(context), user_id=ensure_user_id(update, context))
    if not rows:
        await update.message.reply_text("目前沒有啟用中的目標。")
        return

    lines = ["目前目標："]
    for row in rows:
        lines.append(f"{row['metric']} {row['direction']} {row['target_value']}")
    await update.message.reply_text("\n".join(lines))
