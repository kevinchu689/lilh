from __future__ import annotations

from datetime import date
import re
from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.domain.parsers.goal_description import parse_goal_description
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import (
    ensure_state_layout,
    load_goal,
    local_now,
    save_goal,
    upsert_metric,
)


GOAL_ALIASES = {
    "type": "type",
    "goal_type": "type",
    "cycle_name": "cycle_name",
    "start_date": "start_date",
    "end_date": "end_date",
    "success_definition": "success_definition",
    "target_weight_kg": "target_weight_kg",
    "target_body_fat_pct": "target_body_fat_pct",
    "protein_target_g": "protein_target_g",
    "sleep_target_min": "sleep_target_min",
    "training_days_per_week": "training_days_per_week",
    "weekly_training_sessions": "training_days_per_week",
    "training_split": "training_split",
    "split": "training_split",
    "training_priority": "training_priority",
    "priority": "training_priority",
    "training_types": "training_types",
    "training_modalities": "training_types",
    "modalities": "training_types",
    "preferred_training_days": "preferred_training_days",
    "training_days": "preferred_training_days",
    "session_labels": "session_labels",
    "sessions": "session_labels",
    "preferred_training_time": "preferred_training_time",
    "training_time": "preferred_training_time",
    "workout_reminder_time": "workout_reminder_time",
    "protein_reminder_time": "protein_reminder_time",
    "sleep_winddown_time": "sleep_winddown_time",
    "whoop_import_time": "whoop_import_time",
    "goal_priority_order": "goal_priority_order",
    "priority_order": "goal_priority_order",
}


@owner_only("goal.update")
async def handle_goal_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)
    payload = load_goal(settings)

    if not context.args or context.args[0] in {"show", "view"}:
        await update.message.reply_text(_render_goal(payload))
        return

    updates = _parse_updates(context.args)
    freeform_description = None
    if not updates:
        freeform_description = " ".join(context.args).strip()
        updates = parse_goal_description(freeform_description, today=local_now(settings).date())
    if not updates:
        await update.message.reply_text(
            "用法：/goal type=fat_loss cycle_name=cut_v1 target_weight_kg=75 protein_target_g=160 sleep_target_min=450 training_days_per_week=4\n或直接描述：/goal 我想在8週內減脂到75kg，每週練4天，上下身 split，週一三五六訓練，訓練時間不固定，不需要運動提醒，蛋白質160g，23:00提醒我準備睡覺"
        )
        return

    try:
        apply_goal_updates(payload, updates)
    except ValueError:
        await update.message.reply_text(
            "時間請用 HH:MM，訓練日請用 mon,tue,wed... 例如：/goal training_split=upper_lower preferred_training_days=mon,wed,fri session_labels=upper_a,lower_a,upper_b workout_reminder_time=18:00 sleep_winddown_time=23:00。若想清掉固定時間可用 preferred_training_time=unscheduled workout_reminder_time=off"
        )
        return

    payload["status"] = "active"
    payload["updated_at"] = local_now(settings).isoformat()
    if freeform_description:
        payload["notes"] = [item for item in payload.get("notes", []) if not str(item).startswith("freeform:")]
        payload["notes"].append(f"freeform:{freeform_description[:200]}")
    save_goal(settings, payload)

    append_audit_entry(
        context.application.bot_data["db"],
        action="goal.update",
        target="goals/current.json",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=",".join(sorted(updates)) + (";mode=freeform" if freeform_description else ""),
    )
    prefix = "已從自然語言轉成 active goal。\n" if freeform_description else "已更新 active goal。\n"
    await update.message.reply_text(prefix + _render_goal(payload))


def _parse_updates(args: list[str]) -> dict[str, str]:
    tokens = args[1:] if args and args[0] == "set" else args
    updates: dict[str, str] = {}
    for token in tokens:
        if "=" not in token:
            continue
        raw_key, value = token.split("=", 1)
        key = GOAL_ALIASES.get(raw_key)
        if key and value:
            updates[key] = value
    return updates


def apply_goal_updates(payload: dict[str, Any], updates: dict[str, str]) -> None:
    primary = payload["primary_objective"]
    for key in ("type", "cycle_name", "success_definition"):
        if key in updates:
            primary[key] = updates[key]
    for key in ("start_date", "end_date"):
        if key in updates:
            primary[key] = date.fromisoformat(updates[key]).isoformat()

    if "target_weight_kg" in updates:
        upsert_metric(
            payload["outcome_metrics"],
            metric="weight_kg",
            target_value=float(updates["target_weight_kg"]),
            period="cycle",
            label="target_weight_kg",
        )
    if "target_body_fat_pct" in updates:
        upsert_metric(
            payload["outcome_metrics"],
            metric="body_fat_pct",
            target_value=float(updates["target_body_fat_pct"]),
            period="cycle",
            label="target_body_fat_pct",
        )
    if "protein_target_g" in updates:
        upsert_metric(
            payload["process_targets"],
            metric="protein_g",
            target_value=float(updates["protein_target_g"]),
            period="daily",
            label="protein_target_g",
        )
    if "sleep_target_min" in updates:
        upsert_metric(
            payload["process_targets"],
            metric="sleep_min",
            target_value=float(updates["sleep_target_min"]),
            period="daily",
            label="sleep_target_min",
        )
    if "training_days_per_week" in updates:
        upsert_metric(
            payload["process_targets"],
            metric="training_sessions_per_week",
            target_value=float(updates["training_days_per_week"]),
            period="weekly",
            label="training_days_per_week",
        )

    training_structure = payload["training_structure"]
    reminder_plan = payload["reminder_plan"]
    goal_priority_model = payload.get("goal_priority_model", {})
    if "goal_priority_order" in updates:
        goal_priority_model["order"] = _normalize_goal_priority_order(updates["goal_priority_order"])
    if "training_split" in updates:
        training_structure["split"] = updates["training_split"]
    if "training_priority" in updates:
        training_structure["priority"] = updates["training_priority"]
    if "training_types" in updates:
        training_structure["training_types"] = _normalize_training_types(updates["training_types"])
    if "preferred_training_days" in updates:
        training_structure["preferred_days"] = _normalize_days(updates["preferred_training_days"])
    if "session_labels" in updates:
        training_structure["session_labels"] = _normalize_csv_list(updates["session_labels"])
    if "preferred_training_time" in updates:
        training_structure["preferred_time"] = _normalize_optional_time(updates["preferred_training_time"])
    if "workout_reminder_time" in updates:
        reminder_plan["training_time"] = _normalize_optional_time(updates["workout_reminder_time"])
    if "protein_reminder_time" in updates:
        reminder_plan["protein_time"] = _normalize_optional_time(updates["protein_reminder_time"])
    if "sleep_winddown_time" in updates:
        reminder_plan["sleep_winddown_time"] = _normalize_optional_time(updates["sleep_winddown_time"])
    if "whoop_import_time" in updates:
        reminder_plan["whoop_import_time"] = _normalize_optional_time(updates["whoop_import_time"])


def _render_goal(payload: dict[str, Any]) -> str:
    primary = payload["primary_objective"]
    outcome = {item["metric"]: item["target_value"] for item in payload.get("outcome_metrics", [])}
    process = {item["metric"]: item["target_value"] for item in payload.get("process_targets", [])}
    training = payload.get("training_structure", {})
    reminders = payload.get("reminder_plan", {})
    priority_summary = _goal_priority_summary(payload.get("goal_priority_model", {}).get("order"))
    return "\n".join(
        [
            "目前 active goal：",
            f"狀態：{payload.get('status') or '-'}",
            f"目標優先序：{priority_summary}",
            f"主目標：{primary.get('type') or '-'}",
            f"週期名稱：{primary.get('cycle_name') or '-'}",
            f"開始：{primary.get('start_date') or '-'}",
            f"結束：{primary.get('end_date') or '-'}",
            f"成功定義：{primary.get('success_definition') or '-'}",
            f"目標體重：{_format_value(outcome.get('weight_kg'), 'kg')}",
            f"目標體脂：{_format_value(outcome.get('body_fat_pct'), '%')}",
            f"每週訓練天數：{_format_value(process.get('training_sessions_per_week'), '天')}",
            f"每日蛋白質：{_format_value(process.get('protein_g'), 'g')}",
            f"每日睡眠：{_format_value(process.get('sleep_min'), 'min')}",
            f"訓練 split：{training.get('split') or '-'}",
            f"訓練優先：{training.get('priority') or '-'}",
            f"訓練類型：{', '.join(training.get('training_types', [])) or '-'}",
            f"偏好訓練日：{','.join(training.get('preferred_days', [])) or '-'}",
            f"session labels：{', '.join(training.get('session_labels', [])) or '-'}",
            f"偏好訓練時間：{training.get('preferred_time') or '不固定 / 未設定'}",
            f"訓練提醒：{reminders.get('training_time') or '不提醒'}",
            f"蛋白質提醒：{reminders.get('protein_time') or '-'}",
            f"睡前提醒：{reminders.get('sleep_winddown_time') or '不提醒'}",
            f"Whoop 提醒：{reminders.get('whoop_import_time') or '不提醒'}",
        ]
    )


def _format_value(value: Any, suffix: str) -> str:
    if value in {None, ""}:
        return "-"
    return f"{value}{suffix}"


def _normalize_csv_list(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _normalize_training_types(raw: str) -> list[str]:
    aliases = {
        "strength": "strength",
        "lift": "strength",
        "lifting": "strength",
        "anaerobic": "strength",
        "weight_training": "strength",
        "resistance": "strength",
        "重訓": "strength",
        "無氧": "strength",
        "肌力": "strength",
        "cardio": "cardio",
        "aerobic": "cardio",
        "有氧": "cardio",
        "跑步": "cardio",
        "wing_chun": "wing_chun",
        "wingchun": "wing_chun",
        "詠春": "wing_chun",
        "martial_arts": "wing_chun",
        "combat": "wing_chun",
        "sport_competition": "sport_competition",
        "sport": "sport_competition",
        "competition": "sport_competition",
        "比賽": "sport_competition",
        "球類": "sport_competition",
        "mobility": "mobility",
        "recovery": "mobility",
        "伸展": "mobility",
        "活動度": "mobility",
    }
    normalized: list[str] = []
    for token in _normalize_csv_list(raw):
        mapped = aliases.get(token.lower(), token.lower())
        if mapped not in normalized:
            normalized.append(mapped)
    return normalized


def _normalize_days(raw: str) -> list[str]:
    aliases = {
        "mon": "mon",
        "monday": "mon",
        "tue": "tue",
        "tues": "tue",
        "tuesday": "tue",
        "wed": "wed",
        "wednesday": "wed",
        "thu": "thu",
        "thur": "thu",
        "thurs": "thu",
        "thursday": "thu",
        "fri": "fri",
        "friday": "fri",
        "sat": "sat",
        "saturday": "sat",
        "sun": "sun",
        "sunday": "sun",
    }
    normalized: list[str] = []
    for token in _normalize_csv_list(raw):
        key = aliases.get(token.lower())
        if key and key not in normalized:
            normalized.append(key)
    return normalized


def _normalize_time(raw: str) -> str:
    token = raw.strip()
    if not re.fullmatch(r"\d{2}:\d{2}", token):
        raise ValueError(f"invalid time: {raw}")
    hour, minute = token.split(":")
    if not (0 <= int(hour) <= 23 and 0 <= int(minute) <= 59):
        raise ValueError(f"invalid time: {raw}")
    return token


def _normalize_optional_time(raw: str) -> str | None:
    token = raw.strip()
    if token.lower() in {"off", "none", "unscheduled", "variable", "-", "no"}:
        return None
    if token in {"不提醒", "不固定", "不用", "不需要"}:
        return None
    return _normalize_time(token)


def _normalize_goal_priority_order(raw: str) -> list[str]:
    aliases = {
        "aesthetic": "aesthetic",
        "physique": "aesthetic",
        "體態": "aesthetic",
        "外型": "aesthetic",
        "capability": "capability",
        "performance": "capability",
        "表現": "capability",
        "功能": "capability",
        "好用": "capability",
        "body_size": "body_size",
        "size": "body_size",
        "muscle_size": "body_size",
        "體積": "body_size",
        "變大": "body_size",
    }
    normalized: list[str] = []
    for token in _normalize_csv_list(raw):
        mapped = aliases.get(token.lower(), aliases.get(token, token.lower()))
        if mapped in {"aesthetic", "capability", "body_size"} and mapped not in normalized:
            normalized.append(mapped)
    for fallback in ("aesthetic", "capability", "body_size"):
        if fallback not in normalized:
            normalized.append(fallback)
    return normalized[:3]


def _goal_priority_summary(order: list[str] | None) -> str:
    labels = {
        "aesthetic": "體態",
        "capability": "表現",
        "body_size": "體積",
    }
    values = order or ["aesthetic", "capability", "body_size"]
    return " > ".join(labels.get(item, item) for item in values)
