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

CHECKIN_MENU_PREFIX = "checkinmenu"
CHECKIN_MENU_STEPS = [
    "target_date",
    "sleep_hours",
    "fatigue",
    "stress",
    "soreness_area",
    "training_commitments",
    "weight_kg",
    "note",
]

CHECKIN_STEP_OPTIONS: dict[str, list[tuple[str, str]]] = {
    "target_date": [("今天", "today"), ("昨天", "yesterday")],
    "sleep_hours": [
        ("略過", "skip"),
        ("5 小時", "5"),
        ("6 小時", "6"),
        ("7 小時", "7"),
        ("8 小時", "8"),
        ("9 小時", "9"),
    ],
    "fatigue": [
        ("略過", "skip"),
        ("2", "2"),
        ("4", "4"),
        ("6", "6"),
        ("8", "8"),
        ("10", "10"),
    ],
    "stress": [
        ("略過", "skip"),
        ("2", "2"),
        ("4", "4"),
        ("6", "6"),
        ("8", "8"),
        ("10", "10"),
    ],
    "soreness_area": [
        ("略過", "skip"),
        ("無", "none"),
        ("腿", "legs"),
        ("上肢", "upper_body"),
        ("肩頸", "shoulder_neck"),
        ("全身", "full_body"),
    ],
    "training_commitments": [
        ("重訓 / 無氧", "lift"),
        ("有氧", "cardio"),
        ("F45", "f45"),
        ("詠春", "wing_chun"),
        ("比賽 / 球類", "competition"),
        ("恢復 / mobility", "recovery"),
        ("休息", "rest"),
    ],
}

TRAINING_LABELS = {
    "lift": "重訓 / 無氧",
    "cardio": "有氧",
    "f45": "F45",
    "wing_chun": "詠春",
    "competition": "比賽 / 球類",
    "recovery": "恢復 / mobility",
    "rest": "休息",
}

SORENESS_LABELS = {
    None: "-",
    "legs": "腿",
    "upper_body": "上肢",
    "shoulder_neck": "肩頸",
    "full_body": "全身",
}


@owner_only("checkin.manage")
async def handle_check_in_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)

    if not context.args or context.args[0] in {"menu", "wizard"}:
        await _start_checkin_menu(update, context)
        return

    if context.args[0] in {"show", "view", "list"}:
        checkins = list_recent_checkins(settings, limit=3)
        if not checkins:
            await update.message.reply_text(_usage_text())
            return
        await update.message.reply_text(_render_checkins(checkins))
        return

    parsed = _parse_check_in_args(args=list(context.args), settings=settings)
    if parsed is None:
        await update.message.reply_text(_usage_text())
        return

    checkin = _create_checkin(
        settings=settings,
        connection=context.application.bot_data["db"],
        actor_chat_id=extract_chat_id(update),
        source="telegram",
        **parsed,
    )
    await update.message.reply_text(_render_saved_checkin(checkin))


@owner_only("checkin.menu")
async def handle_check_in_menu_callback(update: Any, context: Any) -> None:
    query = getattr(update, "callback_query", None)
    if query is None:
        return
    await query.answer()

    chat_id = extract_chat_id(update)
    if chat_id is None:
        return

    data = getattr(query, "data", "") or ""
    parts = data.split(":")
    if len(parts) < 2 or parts[0] != CHECKIN_MENU_PREFIX:
        return

    action = parts[1]
    if action == "cancel":
        _drafts(context).pop(chat_id, None)
        await query.edit_message_text("已取消 check-in 精靈。之後可以再用 /check_in 重新開始。")
        return

    draft = _drafts(context).get(chat_id)
    if draft is None:
        await query.edit_message_text("這次 check-in 精靈已失效，請重新輸入 /check_in。")
        return

    if action == "confirm":
        await _confirm_checkin_menu(update, context, draft)
        return

    if action == "toggle":
        if len(parts) < 4:
            return
        step = parts[2]
        value = parts[3]
        if step != "training_commitments":
            return
        draft["training_commitments"] = _toggle_training_commitment(
            draft.get("training_commitments", []),
            value,
        )
        text, markup = _render_step(step, draft)
        await query.edit_message_text(text, reply_markup=markup)
        return

    if action == "next":
        if len(parts) < 3:
            return
        step = parts[2]
        next_step = _next_step(step)
        if next_step is None:
            text, markup = _render_summary(draft)
        else:
            text, markup = _render_step(next_step, draft)
        await query.edit_message_text(text, reply_markup=markup)
        return

    if action == "input":
        if len(parts) < 3:
            return
        field = parts[2]
        if field not in {"weight_kg", "note"}:
            return
        draft["awaiting_text"] = field
        text, markup = _render_text_prompt(field, draft)
        await query.edit_message_text(text, reply_markup=markup)
        return

    if action == "skip_text":
        if len(parts) < 3:
            return
        field = parts[2]
        if field not in {"weight_kg", "note"}:
            return
        draft["awaiting_text"] = None
        draft[field] = None
        next_step = _next_step(field)
        if next_step is None:
            text, markup = _render_summary(draft)
        else:
            text, markup = _render_step(next_step, draft)
        await query.edit_message_text(text, reply_markup=markup)
        return

    if action == "set":
        if len(parts) < 4:
            return
        step = parts[2]
        value = parts[3]
        _apply_single_value(draft, step=step, value=value)
        next_step = _next_step(step)
        if next_step is None:
            text, markup = _render_summary(draft)
        else:
            text, markup = _render_step(next_step, draft)
        await query.edit_message_text(text, reply_markup=markup)


@owner_only("checkin.menu")
async def handle_check_in_menu_text(update: Any, context: Any) -> None:
    settings = get_settings(context)
    chat_id = extract_chat_id(update)
    message = getattr(update, "message", None)
    if chat_id is None or message is None:
        return

    draft = _drafts(context).get(chat_id)
    if draft is None:
        return

    field = draft.get("awaiting_text")
    if field not in {"weight_kg", "note"}:
        return

    raw_text = (getattr(message, "text", None) or "").strip()
    if not raw_text:
        return

    if raw_text.lower() in {"skip", "略過"}:
        draft[field] = None
    elif field == "weight_kg":
        try:
            draft[field] = _normalize_float(raw_text, minimum=20, maximum=300)
        except ValueError:
            text, markup = _render_text_prompt(field, draft, helper_text="體重請輸入 20 到 300 之間的數字，例如 78.2")
            await message.reply_text(text, reply_markup=markup)
            return
    else:
        draft[field] = raw_text

    draft["awaiting_text"] = None
    next_step = _next_step(field)
    if next_step is None:
        text, markup = _render_summary(draft)
    else:
        text, markup = _render_step(next_step, draft)
    await message.reply_text(text, reply_markup=markup)


def _parse_check_in_args(*, args: list[str], settings: Any) -> dict[str, Any] | None:
    target_date = local_now(settings).date()
    remaining = list(args)
    if remaining and remaining[0] == "yesterday":
        target_date = target_date - timedelta(days=1)
        remaining = remaining[1:]
    elif remaining and remaining[0] == "today":
        remaining = remaining[1:]

    weight_kg: float | None = None
    sleep_hours: float | None = None
    fatigue: int | None = None
    stress: int | None = None
    soreness_area: str | None = None
    training_commitments: list[str] = []
    note_tokens: list[str] = []

    try:
        for token in remaining:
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
        return None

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
        return None

    return {
        "target_date": target_date,
        "weight_kg": weight_kg,
        "sleep_hours": sleep_hours,
        "fatigue": fatigue,
        "stress": stress,
        "soreness_area": soreness_area,
        "training_commitments": training_commitments,
        "note": note,
    }


async def _start_checkin_menu(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)
    chat_id = extract_chat_id(update)
    if chat_id is None:
        return

    draft = _default_draft()
    _drafts(context)[chat_id] = draft
    text, markup = _render_step("target_date", draft)
    await update.message.reply_text(text, reply_markup=markup)


async def _confirm_checkin_menu(update: Any, context: Any, draft: dict[str, Any]) -> None:
    query = update.callback_query
    settings = get_settings(context)
    if query is None:
        return
    if not _has_meaningful_checkin_data(draft):
        text, markup = _render_summary(draft, helper_text="至少填一個欄位，我才有辦法產出有用的 Today Plan。")
        await query.edit_message_text(text, reply_markup=markup)
        return

    checkin = _create_checkin(
        settings=settings,
        connection=context.application.bot_data["db"],
        actor_chat_id=extract_chat_id(update),
        source="telegram_menu",
        target_date=_resolve_target_date(settings, draft.get("target_date") or "today"),
        weight_kg=_float_or_none(draft.get("weight_kg")),
        sleep_hours=_float_or_none(draft.get("sleep_hours")),
        fatigue=_int_or_none(draft.get("fatigue")),
        stress=_int_or_none(draft.get("stress")),
        soreness_area=_normalize_soreness_area_value(draft.get("soreness_area")),
        training_commitments=list(draft.get("training_commitments", [])),
        note=(draft.get("note") or None),
    )
    chat_id = extract_chat_id(update)
    if chat_id is not None:
        _drafts(context).pop(chat_id, None)
    await query.edit_message_text(_render_saved_checkin(checkin))


def _create_checkin(
    *,
    settings: Any,
    connection: Any,
    actor_chat_id: int | None,
    source: str,
    target_date: Any,
    weight_kg: float | None,
    sleep_hours: float | None,
    fatigue: int | None,
    stress: int | None,
    soreness_area: str | None,
    training_commitments: list[str],
    note: str | None,
) -> dict[str, Any]:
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
        source=source,
    )
    append_audit_entry(
        connection,
        action="checkin.create",
        target=checkin["id"],
        outcome="ok",
        actor_chat_id=actor_chat_id,
        detail=(
            f"date={checkin['date']};weight={weight_kg};sleep_hours={sleep_hours};"
            f"fatigue={fatigue};stress={stress};training={','.join(training_commitments)};source={source}"
        ),
    )
    return checkin


def _default_draft() -> dict[str, Any]:
    return {
        "target_date": "today",
        "sleep_hours": None,
        "fatigue": None,
        "stress": None,
        "soreness_area": None,
        "training_commitments": [],
        "weight_kg": None,
        "note": None,
        "awaiting_text": None,
    }


def _render_step(
    step: str,
    draft: dict[str, Any],
    *,
    helper_text: str | None = None,
) -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    title_map = {
        "target_date": "1/8 選今天還是補昨天",
        "sleep_hours": "2/8 選睡眠時數",
        "fatigue": "3/8 選疲勞程度",
        "stress": "4/8 選壓力程度",
        "soreness_area": "5/8 選痠痛部位",
        "training_commitments": "6/8 選今天已知訓練安排（可多選）",
        "weight_kg": "7/8 要不要補體重",
        "note": "8/8 要不要補一句說明",
    }

    if step == "training_commitments":
        current = set(draft.get("training_commitments", []))
        buttons = [
            [
                InlineKeyboardButton(
                    ("[x] " if value in current else "[ ] ") + label,
                    callback_data=f"{CHECKIN_MENU_PREFIX}:toggle:{step}:{value}",
                )
            ]
            for label, value in CHECKIN_STEP_OPTIONS[step]
        ]
        buttons.append([InlineKeyboardButton("下一步", callback_data=f"{CHECKIN_MENU_PREFIX}:next:{step}")])
    elif step in {"weight_kg", "note"}:
        label = "輸入體重" if step == "weight_kg" else "輸入補充"
        buttons = [
            [InlineKeyboardButton(label, callback_data=f"{CHECKIN_MENU_PREFIX}:input:{step}")],
            [InlineKeyboardButton("略過", callback_data=f"{CHECKIN_MENU_PREFIX}:skip_text:{step}")],
        ]
    else:
        buttons = [
            [
                InlineKeyboardButton(
                    label,
                    callback_data=f"{CHECKIN_MENU_PREFIX}:set:{step}:{value}",
                )
            ]
            for label, value in CHECKIN_STEP_OPTIONS[step]
        ]
    buttons.append([InlineKeyboardButton("取消", callback_data=f"{CHECKIN_MENU_PREFIX}:cancel")])
    text = "\n".join(
        [
            "check-in 精靈",
            title_map[step],
            "",
            *(["提示：" + helper_text, ""] if helper_text else []),
            _draft_summary(draft),
        ]
    )
    return text, InlineKeyboardMarkup(buttons)


def _render_text_prompt(
    field: str,
    draft: dict[str, Any],
    *,
    helper_text: str | None = None,
) -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    prompt_map = {
        "weight_kg": "請直接輸入今天體重，例如 78.2",
        "note": "請直接輸入一句補充，例如 今天行程很滿",
    }
    buttons = [
        [InlineKeyboardButton("略過", callback_data=f"{CHECKIN_MENU_PREFIX}:skip_text:{field}")],
        [InlineKeyboardButton("取消", callback_data=f"{CHECKIN_MENU_PREFIX}:cancel")],
    ]
    text = "\n".join(
        [
            "check-in 精靈",
            prompt_map[field],
            "",
            *(["提示：" + helper_text, ""] if helper_text else []),
            _draft_summary(draft),
        ]
    )
    return text, InlineKeyboardMarkup(buttons)


def _render_summary(
    draft: dict[str, Any],
    *,
    helper_text: str | None = None,
) -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    buttons = [
        [InlineKeyboardButton("確認並儲存", callback_data=f"{CHECKIN_MENU_PREFIX}:confirm")],
        [InlineKeyboardButton("取消", callback_data=f"{CHECKIN_MENU_PREFIX}:cancel")],
    ]
    text = "\n".join(
        [
            "check-in 精靈",
            "請確認這份今日狀態：",
            "",
            *(["提示：" + helper_text, ""] if helper_text else []),
            _draft_summary(draft),
        ]
    )
    return text, InlineKeyboardMarkup(buttons)


def _draft_summary(draft: dict[str, Any]) -> str:
    return "\n".join(
        [
            f"日期：{_target_date_label(draft.get('target_date'))}",
            f"睡眠：{_format_float(_float_or_none(draft.get('sleep_hours')), 'h')}",
            f"疲勞：{draft.get('fatigue') if draft.get('fatigue') is not None else '-'}",
            f"壓力：{draft.get('stress') if draft.get('stress') is not None else '-'}",
            f"痠痛部位：{SORENESS_LABELS.get(_normalize_soreness_area_value(draft.get('soreness_area')), draft.get('soreness_area') or '-')}",
            f"今日訓練：{_training_summary(draft.get('training_commitments', []))}",
            f"體重：{_format_float(_float_or_none(draft.get('weight_kg')), 'kg')}",
            f"補充：{draft.get('note') or '-'}",
        ]
    )


def _target_date_label(value: str | None) -> str:
    if value == "yesterday":
        return "昨天"
    return "今天"


def _training_summary(values: list[str]) -> str:
    if not values:
        return "-"
    return ", ".join(TRAINING_LABELS.get(item, item) for item in values)


def _toggle_training_commitment(current: list[str], value: str) -> list[str]:
    items = list(current)
    if value == "rest":
        return [] if "rest" in items else ["rest"]
    if "rest" in items:
        items.remove("rest")
    if value in items:
        items.remove(value)
    else:
        items.append(value)
    return items


def _apply_single_value(draft: dict[str, Any], *, step: str, value: str) -> None:
    if step == "target_date":
        draft[step] = "yesterday" if value == "yesterday" else "today"
        return
    if value == "skip":
        draft[step] = None
        return
    if step == "soreness_area":
        draft[step] = None if value in {"skip", "none"} else value
        return
    if step in {"sleep_hours", "weight_kg"}:
        draft[step] = float(value)
        return
    if step in {"fatigue", "stress"}:
        draft[step] = int(value)
        return
    draft[step] = value


def _has_meaningful_checkin_data(draft: dict[str, Any]) -> bool:
    return any(
        [
            draft.get("sleep_hours") is not None,
            draft.get("fatigue") is not None,
            draft.get("stress") is not None,
            _normalize_soreness_area_value(draft.get("soreness_area")) is not None,
            bool(draft.get("training_commitments")),
            draft.get("weight_kg") is not None,
            bool((draft.get("note") or "").strip()),
        ]
    )


def _next_step(current_step: str) -> str | None:
    try:
        index = CHECKIN_MENU_STEPS.index(current_step)
    except ValueError:
        return None
    if index + 1 >= len(CHECKIN_MENU_STEPS):
        return None
    return CHECKIN_MENU_STEPS[index + 1]


def _drafts(context: Any) -> dict[int, dict[str, Any]]:
    return context.application.bot_data.setdefault("checkin_menu_drafts", {})


def _resolve_target_date(settings: Any, token: str) -> Any:
    target_date = local_now(settings).date()
    if token == "yesterday":
        return target_date - timedelta(days=1)
    return target_date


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
        if normalized == "rest":
            return ["rest"]
        if "rest" in items:
            items.remove("rest")
        if normalized not in items:
            items.append(normalized)
    return items


def _normalize_soreness_area_value(value: Any) -> str | None:
    if value in {None, "", "skip", "none"}:
        return None
    return str(value)


def _float_or_none(value: Any) -> float | None:
    if value in {None, ""}:
        return None
    return float(value)


def _int_or_none(value: Any) -> int | None:
    if value in {None, ""}:
        return None
    return int(value)


def _format_float(value: float | None, suffix: str) -> str:
    if value is None:
        return "-"
    return f"{value:g}{suffix}"


def _render_saved_checkin(checkin: dict[str, Any]) -> str:
    training = _training_summary(checkin.get("training_commitments", []))
    soreness = SORENESS_LABELS.get(
        _normalize_soreness_area_value(checkin.get("soreness_area")),
        checkin.get("soreness_area") or "-",
    )
    return "\n".join(
        [
            f"已記錄 check-in：{checkin['date']}",
            f"體重：{_format_float(checkin.get('weight_kg'), 'kg')}",
            f"睡眠：{_format_float(checkin.get('sleep_hours'), 'h')}",
            f"疲勞：{checkin.get('fatigue') if checkin.get('fatigue') is not None else '-'}",
            f"壓力：{checkin.get('stress') if checkin.get('stress') is not None else '-'}",
            f"痠痛部位：{soreness}",
            f"今日訓練：{training}",
            f"補充：{checkin.get('note') or '-'}",
        ]
    )


def _usage_text() -> str:
    return (
        "用法：/check_in 會開啟選單精靈\n"
        "手動輸入也可以：/check_in weight_kg=78.2 sleep_hours=6.5 fatigue=4 stress=5 soreness_area=legs training=wing_chun,f45 今天行程很滿\n"
        "可補昨天：/check_in yesterday sleep_hours=5.5 fatigue=8 stress=9 training=rest\n"
        "查看最近紀錄：/check_in list"
    )


def _render_checkins(checkins: list[dict[str, Any]]) -> str:
    lines = ["最近的 check-ins："]
    for item in checkins:
        training = _training_summary(item.get("training_commitments", []))
        soreness = SORENESS_LABELS.get(
            _normalize_soreness_area_value(item.get("soreness_area")),
            item.get("soreness_area") or "-",
        )
        lines.append(
            f"{item['date']} 體重={_format_float(item.get('weight_kg'), 'kg')} 睡眠={_format_float(item.get('sleep_hours'), 'h')} "
            f"疲勞={item.get('fatigue') or '-'} 壓力={item.get('stress') or '-'} "
            f"痠痛={soreness} 訓練={training} 補充={item.get('note') or '-'}"
        )
    return "\n".join(lines)
