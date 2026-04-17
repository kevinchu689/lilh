from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import re

from wellness.db.repos.users import get_or_create_user
from wellness.handlers.guard import extract_chat_id, extract_display_name

EMBEDDED_COMMAND_RE = re.compile(r"^/[A-Za-z0-9_]+$")


def get_connection(context: Any) -> Any:
    return context.application.bot_data["db"]


def get_settings(context: Any) -> Any:
    return context.application.bot_data["settings"]


def current_ts() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp())


def ensure_user_id(update: Any, context: Any) -> int:
    chat_id = extract_chat_id(update)
    if chat_id is None:
        raise ValueError("Could not resolve Telegram chat id from update")
    return get_or_create_user(
        get_connection(context),
        telegram_id=chat_id,
        display_name=extract_display_name(update),
    )


def contains_embedded_command(args: list[str]) -> bool:
    return any(EMBEDDED_COMMAND_RE.match(token) for token in args)
