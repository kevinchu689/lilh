from __future__ import annotations

from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_connection, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.planning.today import build_today_plan, render_today_plan, render_today_plan_markdown
from wellness.state.store import save_daily_plan


@owner_only("today.generate")
async def handle_today_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    connection = get_connection(context)
    user_id = ensure_user_id(update, context)
    plan = build_today_plan(connection, settings, user_id=user_id)
    markdown = render_today_plan_markdown(plan)
    path = save_daily_plan(settings, markdown, current=plan.generated_at)

    append_audit_entry(
        connection,
        action="today.generate",
        target=str(path),
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=f"confidence={plan.confidence};training_target_source={plan.training_target_source}",
    )
    await update.message.reply_text(render_today_plan(plan))
