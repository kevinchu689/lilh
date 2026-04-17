from __future__ import annotations

from contextlib import suppress
from typing import Any

from wellness.db.connection import close_database
from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.guard import extract_chat_id, owner_only


@owner_only("lock")
async def handle_lock_command(update: Any, context: Any) -> None:
    context.application.bot_data["locked"] = True
    append_audit_entry(
        context.application.bot_data["db"],
        action="lock",
        target="session",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail="session locked",
    )
    await update.message.reply_text("已上鎖。使用 /unlock <PIN> 解鎖。")


@owner_only("unlock")
async def handle_unlock_command(update: Any, context: Any) -> None:
    settings = context.application.bot_data["settings"]
    submitted_pin = context.args[0] if context.args else ""
    if not settings.session_pin:
        context.application.bot_data["locked"] = False
        await update.message.reply_text("未設定 PIN，已解除鎖定。")
        return

    if submitted_pin != settings.session_pin:
        await update.message.reply_text("PIN 錯誤。")
        return

    context.application.bot_data["locked"] = False
    append_audit_entry(
        context.application.bot_data["db"],
        action="unlock",
        target="session",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail="session unlocked",
    )
    await update.message.reply_text("已解鎖。")


@owner_only("panic")
async def handle_panic_command(update: Any, context: Any) -> None:
    connection = context.application.bot_data.get("db")
    if connection is not None:
        append_audit_entry(
            connection,
            action="panic",
            target="application",
            outcome="ok",
            actor_chat_id=extract_chat_id(update),
            detail="panic requested by owner",
        )
        close_database(connection)

    context.application.bot_data["db"] = None
    context.application.bot_data["panic_mode"] = True

    await update.message.reply_text("已進入 panic mode，請重新載入金鑰後再啟動 bot。")
    with suppress(Exception):
        await context.application.stop()
