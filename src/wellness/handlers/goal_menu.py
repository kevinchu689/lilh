from __future__ import annotations

from datetime import timedelta
from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.goal import apply_goal_updates, _render_goal
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import ensure_state_layout, load_goal, local_now, save_goal


MENU_PREFIX = "goalmenu"
MENU_STEPS = [
    "objective",
    "cycle_weeks",
    "training_days_per_week",
    "training_types",
    "training_split",
    "protein_target_g",
    "sleep_target_min",
    "preferred_training_time",
    "workout_reminder_time",
    "sleep_winddown_time",
]


STEP_OPTIONS: dict[str, list[tuple[str, str]]] = {
    "objective": [
        ("減脂並保留表現", "fat_loss"),
        ("增肌", "muscle_gain"),
        ("維持", "maintenance"),
        ("恢復優先", "recovery_first"),
    ],
    "cycle_weeks": [("6 週", "6"), ("8 週", "8"), ("12 週", "12")],
    "training_days_per_week": [("3 天", "3"), ("4 天", "4"), ("5 天", "5")],
    "training_types": [
        ("無氧 / 重訓", "strength"),
        ("有氧", "cardio"),
        ("詠春 / 武術", "wing_chun"),
        ("運動比賽", "sport_competition"),
        ("恢復 / mobility", "mobility"),
    ],
    "training_split": [
        ("Mixed Modal", "mixed_modal"),
        ("Upper / Lower", "upper_lower"),
        ("Push / Pull / Legs", "push_pull_legs"),
        ("Full Body", "full_body"),
    ],
    "protein_target_g": [("140g", "140"), ("160g", "160"), ("180g", "180")],
    "sleep_target_min": [("7 小時", "420"), ("7.5 小時", "450"), ("8 小時", "480")],
    "preferred_training_time": [
        ("不固定", "unscheduled"),
        ("07:00", "07:00"),
        ("18:00", "18:00"),
        ("18:30", "18:30"),
        ("19:00", "19:00"),
    ],
    "workout_reminder_time": [
        ("不提醒", "off"),
        ("提前 30 分", "auto_minus_30"),
        ("17:30", "17:30"),
        ("18:00", "18:00"),
        ("18:30", "18:30"),
    ],
    "sleep_winddown_time": [("22:30", "22:30"), ("23:00", "23:00"), ("23:30", "23:30")],
}


@owner_only("goal.menu")
async def handle_goal_menu_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)
    chat_id = extract_chat_id(update)
    if chat_id is None:
        return

    draft = {
        "objective": None,
        "cycle_weeks": None,
        "training_days_per_week": None,
        "training_types": None,
        "training_split": None,
        "protein_target_g": None,
        "sleep_target_min": None,
        "preferred_training_time": None,
        "workout_reminder_time": None,
        "sleep_winddown_time": None,
    }
    _drafts(context)[chat_id] = draft
    text, markup = _render_step("objective", draft)
    await update.message.reply_text(text, reply_markup=markup)


@owner_only("goal.menu")
async def handle_goal_menu_callback(update: Any, context: Any) -> None:
    query = getattr(update, "callback_query", None)
    if query is None:
        return
    await query.answer()

    chat_id = extract_chat_id(update)
    if chat_id is None:
        return

    data = getattr(query, "data", "") or ""
    parts = data.split(":")
    if len(parts) < 2 or parts[0] != MENU_PREFIX:
        return

    action = parts[1]
    if action == "cancel":
        _drafts(context).pop(chat_id, None)
        await query.edit_message_text("已取消目標精靈。之後可以再用 /goal_menu 重新開始。")
        return

    draft = _drafts(context).get(chat_id)
    if draft is None:
        draft = {
            "objective": None,
            "cycle_weeks": None,
            "training_days_per_week": None,
            "training_types": None,
            "training_split": None,
            "protein_target_g": None,
            "sleep_target_min": None,
            "preferred_training_time": None,
            "workout_reminder_time": None,
            "sleep_winddown_time": None,
        }
        _drafts(context)[chat_id] = draft

    if action == "confirm":
        await _confirm_goal_menu(update, context, draft)
        return

    if action == "toggle":
        if len(parts) < 4:
            return
        step = parts[2]
        value = parts[3]
        current = _split_multi_value(draft.get(step))
        if value in current:
            current.remove(value)
        else:
            current.append(value)
        draft[step] = ",".join(current) if current else None
        text, markup = _render_step(step, draft)
        await query.edit_message_text(text, reply_markup=markup)
        return

    if action == "next":
        if len(parts) < 3:
            return
        step = parts[2]
        if step == "training_types" and not _split_multi_value(draft.get("training_types")):
            text, markup = _render_step(step, draft, helper_text="至少先選一種訓練類型。")
            await query.edit_message_text(text, reply_markup=markup)
            return
        next_step = _next_step(step)
    else:
        if len(parts) < 4:
            return
        step = parts[2]
        value = parts[3]
        draft[step] = value
        next_step = _next_step(step)
    if next_step is None:
        text, markup = _render_summary(draft)
    else:
        text, markup = _render_step(next_step, draft)
    await query.edit_message_text(text, reply_markup=markup)


async def _confirm_goal_menu(update: Any, context: Any, draft: dict[str, str | None]) -> None:
    query = update.callback_query
    settings = get_settings(context)
    payload = load_goal(settings)
    updates = draft_to_goal_updates(draft, today=local_now(settings).date())
    apply_goal_updates(payload, updates)
    payload["status"] = "active"
    payload["updated_at"] = local_now(settings).isoformat()
    save_goal(settings, payload)
    append_audit_entry(
        context.application.bot_data["db"],
        action="goal.menu",
        target="goals/current.json",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail="wizard_confirmed",
    )
    chat_id = extract_chat_id(update)
    if chat_id is not None:
        _drafts(context).pop(chat_id, None)
    await query.edit_message_text("已透過目標精靈更新 active goal。\n" + _render_goal(payload))


def draft_to_goal_updates(draft: dict[str, str | None], *, today: Any) -> dict[str, str]:
    objective = draft["objective"] or "fat_loss"
    cycle_weeks = int(draft["cycle_weeks"] or 8)
    training_days = int(draft["training_days_per_week"] or 4)
    split = draft["training_split"] or "upper_lower"
    preferred_training_time = _goal_training_time_value(draft["preferred_training_time"])
    workout_reminder_time = _goal_training_reminder_value(
        draft["workout_reminder_time"],
        training_time=preferred_training_time,
    )

    updates = {
        "type": objective,
        "cycle_name": f"{objective}_{cycle_weeks}w",
        "start_date": today.isoformat(),
        "end_date": (today + timedelta(days=cycle_weeks * 7 - 1)).isoformat(),
        "training_days_per_week": str(training_days),
        "training_types": draft["training_types"] or _default_training_types_for_split(split),
        "training_split": split,
        "training_priority": _training_priority_for_objective(objective),
        "preferred_training_days": ",".join(_recommended_days(training_days)),
        "session_labels": ",".join(
            _default_session_labels(
                split,
                training_days,
                _split_multi_value(draft["training_types"] or _default_training_types_for_split(split)),
            )
        ),
        "protein_target_g": draft["protein_target_g"] or "160",
        "sleep_target_min": draft["sleep_target_min"] or "450",
        "preferred_training_time": preferred_training_time,
        "workout_reminder_time": workout_reminder_time,
        "sleep_winddown_time": draft["sleep_winddown_time"] or "23:00",
        "success_definition": _success_definition(draft),
    }
    return updates


def _recommended_days(training_days: int) -> list[str]:
    presets = {
        3: ["mon", "wed", "fri"],
        4: ["mon", "wed", "fri", "sat"],
        5: ["mon", "tue", "wed", "fri", "sat"],
    }
    return presets.get(training_days, ["mon", "wed", "fri"])


def _default_session_labels(split: str, training_days: int, training_types: list[str]) -> list[str]:
    if split == "mixed_modal" or ("strength" not in training_types and training_types):
        return _mixed_modal_labels(training_types or ["cardio"], training_days)

    labels = {
        "upper_lower": ["upper_a", "lower_a", "upper_b", "lower_b", "upper_c"],
        "push_pull_legs": ["push", "pull", "legs", "upper", "lower"],
        "full_body": ["full_body_1", "full_body_2", "full_body_3", "full_body_4", "full_body_5"],
    }.get(split, ["session_1", "session_2", "session_3", "session_4", "session_5"])
    return labels[:training_days]


def _mixed_modal_labels(training_types: list[str], training_days: int) -> list[str]:
    labels: list[str] = []
    counters = {item: 0 for item in training_types}
    order = training_types or ["cardio"]
    for index in range(training_days):
        item = order[index % len(order)]
        counters[item] = counters.get(item, 0) + 1
        labels.append(f"{item}_{counters[item]}")
    return labels


def _training_priority_for_objective(objective: str) -> str:
    mapping = {
        "fat_loss": "performance",
        "muscle_gain": "hypertrophy",
        "maintenance": "consistency",
        "recovery_first": "recovery",
    }
    return mapping.get(objective, "consistency")


def _resolve_training_reminder(training_time: str, reminder_value: str) -> str:
    if reminder_value != "auto_minus_30":
        return reminder_value
    hour, minute = [int(part) for part in training_time.split(":")]
    total = (hour * 60 + minute - 30) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


def _goal_training_time_value(raw: str | None) -> str:
    if not raw or raw == "unscheduled":
        return "unscheduled"
    return raw


def _goal_training_reminder_value(raw: str | None, *, training_time: str) -> str:
    reminder = raw or "off"
    if training_time == "unscheduled":
        return "off" if reminder == "auto_minus_30" else reminder
    if reminder == "auto_minus_30":
        return _resolve_training_reminder(training_time, reminder)
    return reminder


def _success_definition(draft: dict[str, str | None]) -> str:
    objective = {
        "fat_loss": "減脂並保留訓練表現",
        "muscle_gain": "增肌並維持恢復品質",
        "maintenance": "維持體態與訓練一致性",
        "recovery_first": "把恢復品質放回第一優先",
    }.get(draft["objective"] or "fat_loss", "建立穩定的一致性")
    return objective


def _render_step(
    step: str,
    draft: dict[str, str | None],
    *,
    helper_text: str | None = None,
) -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    title_map = {
        "objective": "1/10 選主目標",
        "cycle_weeks": "2/10 選週期長度",
        "training_days_per_week": "3/10 選每週訓練天數",
        "training_types": "4/10 選訓練類型（可多選）",
        "training_split": "5/10 選訓練 split",
        "protein_target_g": "6/10 選蛋白質目標",
        "sleep_target_min": "7/10 選睡眠目標",
        "preferred_training_time": "8/10 選常訓練時間（可不固定）",
        "workout_reminder_time": "9/10 選訓練提醒（可關閉）",
        "sleep_winddown_time": "10/10 選睡前提醒時間",
    }
    if step == "training_types":
        current = set(_split_multi_value(draft.get(step)))
        buttons = [
            [
                InlineKeyboardButton(
                    ("[x] " if value in current else "[ ] ") + label,
                    callback_data=f"{MENU_PREFIX}:toggle:{step}:{value}",
                )
            ]
            for label, value in STEP_OPTIONS[step]
        ]
        buttons.append([InlineKeyboardButton("下一步", callback_data=f"{MENU_PREFIX}:next:{step}")])
    else:
        buttons = [
            [
                InlineKeyboardButton(
                    label,
                    callback_data=f"{MENU_PREFIX}:set:{step}:{value}",
                )
            ]
            for label, value in STEP_OPTIONS[step]
        ]
    buttons.append([InlineKeyboardButton("取消", callback_data=f"{MENU_PREFIX}:cancel")])
    text = "\n".join(
        [
            "目標精靈",
            title_map[step],
            "",
            *(["提示：" + helper_text, ""] if helper_text else []),
            _draft_summary(draft),
        ]
    )
    return text, InlineKeyboardMarkup(buttons)


def _render_summary(draft: dict[str, str | None]) -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    buttons = [
        [InlineKeyboardButton("確認並儲存", callback_data=f"{MENU_PREFIX}:confirm")],
        [InlineKeyboardButton("取消", callback_data=f"{MENU_PREFIX}:cancel")],
    ]
    text = "\n".join(
        [
            "目標精靈",
            "請確認這份第一版目標：",
            "",
            _draft_summary(draft),
        ]
    )
    return text, InlineKeyboardMarkup(buttons)


def _draft_summary(draft: dict[str, str | None]) -> str:
    objective_labels = {value: label for label, value in STEP_OPTIONS["objective"]}
    split_labels = {value: label for label, value in STEP_OPTIONS["training_split"]}
    training_type_labels = {value: label for label, value in STEP_OPTIONS["training_types"]}
    preferred_training_time_labels = {value: label for label, value in STEP_OPTIONS["preferred_training_time"]}
    workout_reminder_labels = {value: label for label, value in STEP_OPTIONS["workout_reminder_time"]}
    return "\n".join(
        [
            f"主目標：{objective_labels.get(draft.get('objective') or '', '-')}",
            f"週期：{draft.get('cycle_weeks') or '-'} 週",
            f"每週訓練：{draft.get('training_days_per_week') or '-'} 天",
            f"訓練類型：{', '.join(training_type_labels.get(item, item) for item in _split_multi_value(draft.get('training_types'))) or '-'}",
            f"split：{split_labels.get(draft.get('training_split') or '', draft.get('training_split') or '-')}",
            f"蛋白質：{draft.get('protein_target_g') or '-'} g",
            f"睡眠：{_sleep_hours_label(draft.get('sleep_target_min'))}",
            f"訓練時間：{preferred_training_time_labels.get(draft.get('preferred_training_time') or '', draft.get('preferred_training_time') or '-')}",
            f"訓練提醒：{workout_reminder_labels.get(draft.get('workout_reminder_time') or '', draft.get('workout_reminder_time') or '-')}",
            f"睡前提醒：{draft.get('sleep_winddown_time') or '-'}",
        ]
    )


def _sleep_hours_label(value: str | None) -> str:
    if value is None:
        return "-"
    try:
        hours = int(value) / 60
    except ValueError:
        return value
    return f"{hours:g} 小時"


def _next_step(current_step: str) -> str | None:
    try:
        index = MENU_STEPS.index(current_step)
    except ValueError:
        return None
    if index + 1 >= len(MENU_STEPS):
        return None
    return MENU_STEPS[index + 1]


def _drafts(context: Any) -> dict[int, dict[str, str | None]]:
    return context.application.bot_data.setdefault("goal_menu_drafts", {})


def _split_multi_value(value: str | None) -> list[str]:
    if not value:
        return []
    return [item for item in value.split(",") if item]


def _default_training_types_for_split(split: str) -> str:
    if split == "mixed_modal":
        return "cardio,mobility"
    return "strength"
