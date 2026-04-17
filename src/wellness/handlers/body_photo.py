from __future__ import annotations

from typing import Any

from wellness.handlers.guard import owner_only


@owner_only("body.pending")
async def handle_body_photo_command(update: Any, context: Any) -> None:
    await update.message.reply_text("身形照片流程尚未接上，下一步會補臉部模糊與加密存放。")
