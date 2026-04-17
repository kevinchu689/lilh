from __future__ import annotations

from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.db.repos.workouts import insert_workout
from wellness.domain.models import WorkoutCreate
from wellness.domain.parsers.lift_parser import parse_lift_notation
from wellness.handlers.common import contains_embedded_command, current_ts, ensure_user_id, get_connection
from wellness.handlers.guard import extract_chat_id, owner_only


@owner_only("workout.help")
async def handle_workout_help_command(update: Any, context: Any) -> None:
    await update.message.reply_text("先支援 /lift，例如：/lift BenchPress 3x8 @60kg")


@owner_only("workout.create")
async def handle_lift_command(update: Any, context: Any) -> None:
    if contains_embedded_command(context.args):
        await update.message.reply_text("請把每個指令分開送出，不要把多個 /command 貼在同一則訊息。")
        return

    raw_text = " ".join(context.args).strip()
    if not raw_text:
        await update.message.reply_text("用法：/lift BenchPress 3x8 @60kg")
        return

    try:
        parsed_sets = parse_lift_notation(raw_text)
    except ValueError as exc:
        await update.message.reply_text(str(exc))
        return

    workout = WorkoutCreate(
        user_id=ensure_user_id(update, context),
        started_at=current_ts(),
        category="lift",
        notes=raw_text,
        created_at=current_ts(),
        sets=parsed_sets,
    )

    workout_id = insert_workout(get_connection(context), workout)
    total_volume = sum((item.reps or 0) * (item.weight_kg or 0) for item in parsed_sets)

    append_audit_entry(
        get_connection(context),
        action="workout.create",
        target=f"workouts:{workout_id}",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=raw_text,
    )
    await update.message.reply_text(
        f"已記錄訓練 #{workout_id}：{len(parsed_sets)} 組，總量約 {int(total_volume)} kg"
    )
