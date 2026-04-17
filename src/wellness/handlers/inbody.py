from __future__ import annotations

from typing import Any

from wellness.handlers.guard import owner_only


@owner_only("inbody.pending")
async def handle_inbody_command(update: Any, context: Any) -> None:
    await update.message.reply_text("InBody 手動輸入與 OCR 流程尚未接上。")
