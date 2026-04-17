from __future__ import annotations

from datetime import timedelta
from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import (
    append_checkout,
    ensure_state_layout,
    list_recent_checkouts,
    local_now,
)


STATUS_ALIASES = {
    "yes": "yes",
    "y": "yes",
    "done": "yes",
    "partial": "partial",
    "p": "partial",
    "no": "no",
    "n": "no",
}

BLOCKER_ALIASES = {
    "none": "none",
    "work": "work",
    "fatigue": "fatigue",
    "social": "social",
    "pain": "pain",
    "travel": "travel",
    "other": "other",
}


@owner_only("checkout.manage")
async def handle_check_out_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)

    if not context.args or context.args[0] in {"show", "view", "list"}:
        checkouts = list_recent_checkouts(settings, limit=3)
        if not checkouts:
            await update.message.reply_text(_usage_text())
            return
        await update.message.reply_text(_render_checkouts(checkouts))
        return

    target_date = local_now(settings).date()
    args = list(context.args)
    if args and args[0] == "yesterday":
        target_date = target_date - timedelta(days=1)
        args = args[1:]
    elif args and args[0] == "today":
        args = args[1:]

    training_status: str | None = None
    nutrition_status: str | None = None
    sleep_status: str | None = None
    blocker: str | None = None
    note_tokens: list[str] = []

    try:
        for token in args:
            if token.startswith("training="):
                training_status = _normalize_status(token.split("=", 1)[1])
            elif token.startswith("nutrition="):
                nutrition_status = _normalize_status(token.split("=", 1)[1])
            elif token.startswith("sleep=") or token.startswith("sleep_ready="):
                sleep_status = _normalize_status(token.split("=", 1)[1])
            elif token.startswith("blocker="):
                blocker = _normalize_blocker(token.split("=", 1)[1])
            else:
                note_tokens.append(token)
    except ValueError:
        await update.message.reply_text(_usage_text())
        return

    note = " ".join(note_tokens).strip() or None
    if training_status is None and nutrition_status is None and sleep_status is None and blocker is None and note is None:
        await update.message.reply_text(_usage_text())
        return

    checkout = append_checkout(
        settings,
        target_date=target_date,
        training_status=training_status,
        nutrition_status=nutrition_status,
        sleep_status=sleep_status,
        blocker=blocker,
        note=note,
    )
    append_audit_entry(
        context.application.bot_data["db"],
        action="checkout.create",
        target=checkout["id"],
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=f"date={checkout['date']};training={training_status};nutrition={nutrition_status};sleep={sleep_status};blocker={blocker}",
    )
    await update.message.reply_text(
        "\n".join(
            [
                f"已記錄 check-out：{checkout['date']}",
                f"訓練：{training_status or '-'}",
                f"飲食：{nutrition_status or '-'}",
                f"睡前準備：{sleep_status or '-'}",
                f"阻礙：{blocker or '-'}",
                f"補充：{note or '-'}",
            ]
        )
    )


def _normalize_status(raw: str) -> str:
    token = raw.strip().lower()
    if token not in STATUS_ALIASES:
        raise ValueError(f"unsupported checkout status: {raw}")
    return STATUS_ALIASES[token]


def _normalize_blocker(raw: str) -> str:
    token = raw.strip().lower()
    if token not in BLOCKER_ALIASES:
        raise ValueError(f"unsupported blocker: {raw}")
    return BLOCKER_ALIASES[token]


def _usage_text() -> str:
    return (
        "用法：/check_out training=yes nutrition=partial sleep=yes blocker=work 今天被會議切碎\n"
        "補昨天可用：/check_out yesterday training=no nutrition=partial blocker=travel"
    )


def _render_checkouts(checkouts: list[dict[str, Any]]) -> str:
    lines = ["最近的 check-outs："]
    for item in checkouts:
        lines.append(
            f"{item['date']} 訓練={item.get('training_status') or '-'} 飲食={item.get('nutrition_status') or '-'} "
            f"睡前準備={item.get('sleep_status') or '-'} 阻礙={item.get('blocker') or '-'} 補充={item.get('note') or '-'}"
        )
    return "\n".join(lines)
