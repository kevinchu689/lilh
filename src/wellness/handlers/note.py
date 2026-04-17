from __future__ import annotations

from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import append_note, ensure_state_layout, list_active_notes


@owner_only("note.manage")
async def handle_note_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)

    if not context.args or context.args[0] == "list":
        notes = list_active_notes(settings)
        if not notes:
            await update.message.reply_text("目前沒有有效中的 note。用法：/note category=recovery hours=18 昨晚只睡4小時")
            return
        await update.message.reply_text(_render_notes(notes))
        return

    category = "general"
    valid_for_hours = 24
    tags: list[str] = []
    text_tokens: list[str] = []

    for token in context.args:
        if token.startswith("category="):
            category = token.split("=", 1)[1] or category
        elif token.startswith("hours="):
            valid_for_hours = max(1, min(168, int(token.split("=", 1)[1])))
        elif token.startswith("tags="):
            raw_tags = token.split("=", 1)[1]
            tags = [item for item in raw_tags.split(",") if item]
        else:
            text_tokens.append(token)

    text = " ".join(text_tokens).strip()
    if not text:
        await update.message.reply_text("用法：/note category=recovery hours=18 tags=sleep,fatigue 昨晚只睡4小時")
        return

    note = append_note(
        settings,
        category=category,
        text=text,
        tags=tags,
        valid_for_hours=valid_for_hours,
    )
    append_audit_entry(
        context.application.bot_data["db"],
        action="note.create",
        target=note["id"],
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=f"category={category};hours={valid_for_hours}",
    )
    await update.message.reply_text(
        f"已新增 note：{note['id']}\n類別：{category}\n有效到：{note['valid_until']}\n內容：{text}"
    )


def _render_notes(notes: list[dict[str, Any]]) -> str:
    lines = ["目前有效中的 notes："]
    for note in notes:
        lines.append(f"{note['id']} [{note['category']}] 到 {note['valid_until']} - {note['text']}")
    return "\n".join(lines)
