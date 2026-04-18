from __future__ import annotations

from datetime import timedelta
from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import (
    append_training_quality,
    ensure_state_layout,
    list_recent_training_qualities,
    local_now,
)


SESSION_ALIASES = {
    "lift": "lift",
    "weights": "lift",
    "weight": "lift",
    "strength": "lift",
    "重訓": "lift",
    "無氧": "lift",
    "cardio": "cardio",
    "有氧": "cardio",
    "run": "cardio",
    "running": "cardio",
    "f45": "f45",
    "wing_chun": "wing_chun",
    "wingchun": "wing_chun",
    "詠春": "wing_chun",
    "competition": "competition",
    "sport_competition": "competition",
    "比賽": "competition",
    "recovery": "recovery",
    "mobility": "recovery",
    "恢復": "recovery",
    "other": "other",
}

LEVEL_ALIASES = {
    "low": "low",
    "l": "low",
    "低": "low",
    "medium": "medium",
    "med": "medium",
    "m": "medium",
    "中": "medium",
    "high": "high",
    "h": "high",
    "高": "high",
}

FOCUS_ALIASES = {
    "aesthetic": "aesthetic",
    "physique": "aesthetic",
    "體態": "aesthetic",
    "capability": "capability",
    "performance": "capability",
    "表現": "capability",
    "recovery": "recovery",
    "恢復": "recovery",
    "balanced": "balanced",
    "general": "balanced",
    "平衡": "balanced",
}

SESSION_LABELS = {
    "lift": "重訓 / 無氧",
    "cardio": "有氧",
    "f45": "F45",
    "wing_chun": "詠春",
    "competition": "比賽 / 球類",
    "recovery": "恢復 / mobility",
    "other": "其他",
}

LEVEL_LABELS = {
    "low": "低",
    "medium": "中",
    "high": "高",
}

FOCUS_LABELS = {
    "aesthetic": "體態",
    "capability": "表現",
    "recovery": "恢復",
    "balanced": "平衡",
}


@owner_only("training_quality.manage")
async def handle_training_quality_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)

    if not context.args or context.args[0] in {"show", "view", "list"}:
        rows = list_recent_training_qualities(settings, limit=5)
        if not rows:
            await update.message.reply_text(_usage_text())
            return
        await update.message.reply_text(_render_list(rows))
        return

    target_date = local_now(settings).date()
    args = list(context.args)
    if args and args[0] == "yesterday":
        target_date = target_date - timedelta(days=1)
        args = args[1:]
    elif args and args[0] == "today":
        args = args[1:]

    session_type: str | None = None
    quality_score: int | None = None
    stimulus: str | None = None
    fatigue_cost: str | None = None
    focus: str | None = None
    note_tokens: list[str] = []

    try:
        for token in args:
            if token.startswith("session=") or token.startswith("type="):
                session_type = _normalize_session(token.split("=", 1)[1])
            elif token.startswith("quality="):
                quality_score = _normalize_quality_score(token.split("=", 1)[1])
            elif token.startswith("stimulus="):
                stimulus = _normalize_level(token.split("=", 1)[1])
            elif token.startswith("fatigue=") or token.startswith("fatigue_cost="):
                fatigue_cost = _normalize_level(token.split("=", 1)[1])
            elif token.startswith("focus=") or token.startswith("goal="):
                focus = _normalize_focus(token.split("=", 1)[1])
            else:
                note_tokens.append(token)
    except ValueError:
        await update.message.reply_text(_usage_text())
        return

    note = " ".join(note_tokens).strip() or None
    if session_type is None or quality_score is None or stimulus is None or fatigue_cost is None:
        await update.message.reply_text(_usage_text())
        return

    payload = append_training_quality(
        settings,
        target_date=target_date,
        session_type=session_type,
        quality_score=quality_score,
        stimulus=stimulus,
        fatigue_cost=fatigue_cost,
        focus=focus,
        note=note,
    )
    append_audit_entry(
        context.application.bot_data["db"],
        action="training_quality.create",
        target=payload["id"],
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=(
            f"date={payload['date']};session={session_type};quality={quality_score};"
            f"stimulus={stimulus};fatigue_cost={fatigue_cost};focus={focus or '-'}"
        ),
    )
    await update.message.reply_text(_render_saved(payload))


def _normalize_session(raw: str) -> str:
    token = raw.strip().lower()
    if token not in SESSION_ALIASES:
        raise ValueError(f"unsupported session type: {raw}")
    return SESSION_ALIASES[token]


def _normalize_quality_score(raw: str) -> int:
    value = int(raw.strip())
    if value < 1 or value > 5:
        raise ValueError(f"invalid quality score: {raw}")
    return value


def _normalize_level(raw: str) -> str:
    token = raw.strip().lower()
    if token not in LEVEL_ALIASES:
        raise ValueError(f"unsupported level: {raw}")
    return LEVEL_ALIASES[token]


def _normalize_focus(raw: str) -> str:
    token = raw.strip().lower()
    if token not in FOCUS_ALIASES:
        raise ValueError(f"unsupported focus: {raw}")
    return FOCUS_ALIASES[token]


def _usage_text() -> str:
    return (
        "用法：/training_quality session=wing_chun quality=3 stimulus=medium fatigue=high focus=capability 今天輸出很多但肌肥大刺激有限\n"
        "可補昨天：/training_quality yesterday session=lift quality=4 stimulus=high fatigue=medium focus=aesthetic\n"
        "查看最近紀錄：/training_quality list"
    )


def _render_saved(payload: dict[str, Any]) -> str:
    return "\n".join(
        [
            f"已記錄訓練品質：{payload['date']}",
            f"類型：{SESSION_LABELS.get(payload['session_type'], payload['session_type'])}",
            f"品質：{payload['quality_score']}/5",
            f"刺激：{LEVEL_LABELS.get(payload['stimulus'], payload['stimulus'])}",
            f"疲勞成本：{LEVEL_LABELS.get(payload['fatigue_cost'], payload['fatigue_cost'])}",
            f"對齊目標：{FOCUS_LABELS.get(payload.get('focus'), payload.get('focus') or '-')}",
            f"補充：{payload.get('note') or '-'}",
        ]
    )


def _render_list(rows: list[dict[str, Any]]) -> str:
    lines = ["最近的訓練品質紀錄："]
    for item in rows:
        lines.append(
            f"{item['date']} 類型={SESSION_LABELS.get(item.get('session_type'), item.get('session_type') or '-')} "
            f"品質={item.get('quality_score') or '-'}"
            f"/5 刺激={LEVEL_LABELS.get(item.get('stimulus'), item.get('stimulus') or '-')} "
            f"疲勞成本={LEVEL_LABELS.get(item.get('fatigue_cost'), item.get('fatigue_cost') or '-')} "
            f"對齊目標={FOCUS_LABELS.get(item.get('focus'), item.get('focus') or '-')} "
            f"補充={item.get('note') or '-'}"
        )
    return "\n".join(lines)
