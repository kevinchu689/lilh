from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

from wellness.db.repos.audit import append_audit_entry


Handler = Callable[[Any, Any], Awaitable[object | None]]


def extract_chat_id(update: Any) -> int | None:
    chat = getattr(update, "effective_chat", None)
    if chat is not None:
        return getattr(chat, "id", None)
    message = getattr(update, "message", None)
    if message is not None and getattr(message, "chat", None) is not None:
        return getattr(message.chat, "id", None)
    return None


def extract_display_name(update: Any) -> str | None:
    user = getattr(update, "effective_user", None)
    if user is None:
        return None
    username = getattr(user, "username", None)
    full_name = getattr(user, "full_name", None)
    return username or full_name


def is_owner_chat(update: Any, owner_chat_id: int) -> bool:
    return extract_chat_id(update) == owner_chat_id


def owner_only(action: str) -> Callable[[Handler], Handler]:
    def decorator(func: Handler) -> Handler:
        @wraps(func)
        async def wrapper(update: Any, context: Any) -> object | None:
            settings = context.application.bot_data["settings"]
            connection = context.application.bot_data.get("db")
            chat_id = extract_chat_id(update)

            if chat_id != settings.owner_chat_id:
                if connection is not None:
                    append_audit_entry(
                        connection,
                        action=action,
                        target="owner_only_guard",
                        outcome="denied",
                        actor_chat_id=chat_id,
                        detail="message ignored because chat_id is not allowlisted",
                    )
                return None

            if context.application.bot_data.get("locked") and action not in {"lock", "unlock", "panic"}:
                if connection is not None:
                    append_audit_entry(
                        connection,
                        action=action,
                        target="session_lock",
                        outcome="denied",
                        actor_chat_id=chat_id,
                        detail="message ignored because the bot is locked",
                    )
                message = getattr(update, "message", None)
                if message is not None:
                    await message.reply_text("目前已上鎖，請先使用 /unlock <PIN>。")
                return None

            return await func(update, context)

        return wrapper  # type: ignore[return-value]

    return decorator
