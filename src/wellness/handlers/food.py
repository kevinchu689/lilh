from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from wellness.db.repos.audit import append_audit_entry
from wellness.db.repos.meals import insert_meal
from wellness.domain.models import MealCreate
from wellness.handlers.common import (
    contains_embedded_command,
    current_ts,
    ensure_user_id,
    get_connection,
    get_settings,
)
from wellness.handlers.guard import extract_chat_id, owner_only


FOOD_RE = re.compile(
    r"^\s*(?:(?P<amount>\d+(?:\.\d+)?)\s*(?P<unit>g|kg|ml|份|顆|碗)\s+)?(?P<description>.+?)\s*$",
    re.IGNORECASE,
)


@owner_only("food.create")
async def handle_food_command(update: Any, context: Any) -> None:
    if contains_embedded_command(context.args):
        await update.message.reply_text("請把每個指令分開送出，不要把多個 /command 貼在同一則訊息。")
        return

    raw_text = " ".join(context.args).strip()
    if not raw_text:
        await update.message.reply_text("用法：/food 200g 雞胸肉")
        return

    match = FOOD_RE.match(raw_text)
    if match is None:
        await update.message.reply_text("無法解析食物內容，請改成例如：/food 200g 雞胸肉")
        return

    settings = get_settings(context)
    now = datetime.now(tz=ZoneInfo(settings.timezone))
    description = raw_text if match.group("amount") else match.group("description").strip()

    meal = MealCreate(
        user_id=ensure_user_id(update, context),
        eaten_at=current_ts(),
        meal_type=_infer_meal_type(now.hour),
        description=description,
        source="text",
        created_at=current_ts(),
    )
    meal_id = insert_meal(get_connection(context), meal)
    append_audit_entry(
        get_connection(context),
        action="food.create",
        target=f"meals:{meal_id}",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=description,
    )

    await update.message.reply_text(f"已記錄餐食 #{meal_id}：{description}")


def _infer_meal_type(hour: int) -> str:
    if 5 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 15:
        return "lunch"
    if 17 <= hour < 22:
        return "dinner"
    return "snack"
