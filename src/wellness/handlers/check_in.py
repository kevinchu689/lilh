from __future__ import annotations

from datetime import timedelta
from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import (
    append_checkin,
    ensure_state_layout,
    list_recent_checkins,
    local_now,
)


TRAINING_ALIASES = {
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
    "rest": "rest",
    "休息": "rest",
}


@owner_only("checkin.manage")
async def handle_check_in_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)

    if not context.args or context.args[0] in {"show", "view", "list"}:
        checkins = list_recent_checkins(settings, limit=3)
        if not checkins:
            await update.message.reply_text(_usage_text())
            return
        await update.message.reply_text(_render_checkins(checkins))
        return

    target_date = local_now(settings).date()
    args = list(context.args)
    if args and args[0] == "yesterday":
        target_date = target_date - timedelta(days=1)
        args = args[1:]
    elif args and args[0] == "today":
        args = args[1:]

    weight_kg: float | None = None
    sleep_hours: float | None = None
    fatigue: int | None = None
    stress: int | None = None
    soreness_area: str | None = None
    training_commitments: list[str] = []
    note_tokens: list[str] = []

    try:
        for token in args:
            if token.startswith("weight_kg=") or token.startswith("weight="):
                weight_kg = _normalize_float(token.split("=", 1)[1], minimum=20, maximum=300)
            elif token.startswith("sleep_hours=") or token.startswith("sleep="):
                sleep_hours = _normalize_float(token.split("=", 1)[1], minimum=0, maximum=24)
            elif token.startswith("fatigue="):
                fatigue = _normalize_score(token.split("=", 1)[1])
            elif token.startswith("stress="):
                stress = _normalize_score(token.split("=", 1)[1])
            elif token.startswith("soreness_area=") or token.startswith("soreness="):
                soreness_area = token.split("=", 1)[1].strip() or None
            elif token.startswith("training=") or token.startswith("plan="):
                training_commitments = _normalize_training_commitments(token.split("=", 1)[1])
            else:
                note_tokens.append(token)
    except ValueError:
        await update.message.reply_text(_usage_text())
        return

    note = " ".join(note_tokens).strip() or None
    if (
        weight_kg is None
        and sleep_hours is None
        and fatigue is None
        and stress is None
        and soreness_area is None
        and not training_commitments
        and note is None
    ):
        await update.message.reply_text(_usage_text())
        return

    checkin = append_checkin(
        settings,
        target_date=target_date,
        weight_kg=weight_kg,
        sleep_hours=sleep_hours,
        fatigue=fatigue,
        stress=stress,
        soreness_area=soreness_area,
        training_commitments=training_commitments,
        note=note,
    )
    append_audit_entry(
        context.application.bot_data["db"],
        action="checkin.create",
        target=checkin["id"],
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=(
            f"date={checkin['date']};weight={weight_kg};sleep_hours={sleep_hours};"
            f"fatigue={fatigue};stress={stress};training={','.join(training_commitments)}"
        ),
    )
    await update.message.reply_text(
        "\n".join(
            [
                f"已記錄 check-in：{checkin['date']}",
                f"體重：{_format_float(weight_kg, 'kg')}",
                f"睡眠：{_format_float(sleep_hours, 'h')}",
                f"疲勞：{fatigue if fatigue is not None else '-'}",
                f"壓力：{stress if stress is not None else '-'}",
                f"痠痛部位：{soreness_area or '-'}",
                f"今日訓練：{', '.join(training_commitments) or '-'}",
                f"補充：{note or '-'}",
            ]
        )
    )


def _normalize_float(raw: str, *, minimum: float, maximum: float) -> float:
    value = float(raw.strip())
    if value < minimum or value > maximum:
        raise ValueError(f"out of range: {raw}")
    return value


def _normalize_score(raw: str) -> int:
    value = int(raw.strip())
    if value < 1 or value > 10:
        raise ValueError(f"invalid score: {raw}")
    return value


def _normalize_training_commitments(raw: str) -> list[str]:
    items: list[str] = []
    for token in raw.split(","):
        key = token.strip().lower()
        if not key:
            continue
        normalized = TRAINING_ALIASES.get(key, key)
        if normalized not in items:
            items.append(normalized)
    return items


def _format_float(value: float | None, suffix: str) -> str:
    if value is None:
        return "-"
    return f"{value:g}{suffix}"


def _usage_text() -> str:
    return (
        "用法：/check_in weight_kg=78.2 sleep_hours=6.5 fatigue=4 stress=5 soreness_area=legs training=wing_chun,f45 今天行程很滿\n"
        "可補昨天：/check_in yesterday sleep_hours=5.5 fatigue=8 stress=9 training=rest"
    )


def _render_checkins(checkins: list[dict[str, Any]]) -> str:
    lines = ["最近的 check-ins："]
    for item in checkins:
        training = ", ".join(item.get("training_commitments", [])) or "-"
        lines.append(
            f"{item['date']} 體重={_format_float(item.get('weight_kg'), 'kg')} 睡眠={_format_float(item.get('sleep_hours'), 'h')} "
            f"疲勞={item.get('fatigue') or '-'} 壓力={item.get('stress') or '-'} "
            f"痠痛={item.get('soreness_area') or '-'} 訓練={training} 補充={item.get('note') or '-'}"
        )
    return "\n".join(lines)
