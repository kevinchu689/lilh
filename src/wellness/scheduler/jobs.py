from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from wellness.db.repos.audit import append_audit_entry
from wellness.db.repos.users import get_or_create_user
from wellness.domain.analysis import build_goal_report
from wellness.egress.minimizer import minimize_for_egress
from wellness.planning.today import build_today_plan, render_today_plan, render_today_plan_markdown
from wellness.state.store import (
    append_sent_reminder,
    has_sent_reminder,
    latest_checkout_for_date,
    load_goal,
    save_daily_plan,
)


def register_jobs(application: Any) -> None:
    job_queue = getattr(application, "job_queue", None)
    if job_queue is None:
        return

    settings = application.bot_data["settings"]
    zone = ZoneInfo(settings.timezone)
    job_queue.run_daily(morning_today_plan_job, time=time(hour=7, minute=0, tzinfo=zone))
    job_queue.run_daily(evening_checkout_prompt_job, time=time(hour=22, minute=0, tzinfo=zone))
    job_queue.run_daily(weekly_analysis_job, time=time(hour=18, minute=0, tzinfo=zone))
    job_queue.run_repeating(goal_reminder_dispatch_job, interval=300, first=0)


async def morning_today_plan_job(context: Any) -> None:
    settings = context.application.bot_data["settings"]
    connection = context.application.bot_data.get("db")
    if connection is None:
        return

    user_id = get_or_create_user(
        connection,
        telegram_id=settings.owner_chat_id,
        display_name="owner",
    )
    plan = build_today_plan(connection, settings, user_id=user_id)
    markdown = render_today_plan_markdown(plan)
    path = save_daily_plan(settings, markdown, current=plan.generated_at)
    schedule_lines = _today_schedule_lines(connection, settings, user_id=user_id)
    message = render_today_plan(plan)
    if schedule_lines:
        message = "\n".join([message, "", "今日行程", *schedule_lines])

    append_audit_entry(
        connection,
        action="morning.push",
        target=str(path),
        outcome="ok",
        actor_chat_id=settings.owner_chat_id,
        detail=f"confidence={plan.confidence};freshness={plan.whoop_freshness_level}",
    )
    await context.bot.send_message(chat_id=settings.owner_chat_id, text=message)


async def weekly_analysis_job(context: Any) -> None:
    settings = context.application.bot_data["settings"]
    connection = context.application.bot_data.get("db")
    gateway = context.application.bot_data["gateway"]
    if connection is None:
        return

    zone = ZoneInfo(settings.timezone)
    if datetime.now(tz=zone).weekday() != 6:
        return

    user_row = connection.execute(
        "SELECT id FROM users WHERE telegram_id = ?",
        (settings.owner_chat_id,),
    ).fetchone()
    if user_row is None:
        return

    report = build_goal_report(
        connection,
        user_id=int(user_row["id"]),
        timezone_name=settings.timezone,
        period_days=7,
    )

    if settings.anthropic_api_key:
        try:
            text = gateway.send_goal_report(
                connection,
                actor_chat_id=settings.owner_chat_id,
                report=report,
            )
        except Exception:
            text = ""
        if text:
            await context.bot.send_message(chat_id=settings.owner_chat_id, text=text)
            return

    await context.bot.send_message(
        chat_id=settings.owner_chat_id,
        text=f"本地週摘要：{minimize_for_egress(report)}",
    )


async def evening_checkout_prompt_job(context: Any) -> None:
    settings = context.application.bot_data["settings"]
    connection = context.application.bot_data.get("db")
    if connection is None:
        return

    today = datetime.now(tz=ZoneInfo(settings.timezone)).date()
    existing_checkout = latest_checkout_for_date(settings, today)
    if existing_checkout is not None:
        append_audit_entry(
            connection,
            action="checkout.push",
            target=today.isoformat(),
            outcome="ok",
            actor_chat_id=settings.owner_chat_id,
            detail="skipped_already_logged",
        )
        return

    message = "\n".join(
        [
            "睡前 check-out",
            "請在睡前回我今天的完成度，我明天就能用這筆資料調整 Today Plan。",
            "建議格式：/check_out training=yes nutrition=partial sleep=yes blocker=work 今天被會議切碎",
            "如果今天忘了回，明早也可以補：/check_out yesterday training=no nutrition=partial blocker=travel",
        ]
    )
    append_audit_entry(
        connection,
        action="checkout.push",
        target=today.isoformat(),
        outcome="ok",
        actor_chat_id=settings.owner_chat_id,
        detail="sent_evening_prompt",
    )
    await context.bot.send_message(chat_id=settings.owner_chat_id, text=message)


async def goal_reminder_dispatch_job(context: Any) -> None:
    settings = context.application.bot_data["settings"]
    connection = context.application.bot_data.get("db")
    if connection is None:
        return

    user_id = get_or_create_user(
        connection,
        telegram_id=settings.owner_chat_id,
        display_name="owner",
    )
    now = datetime.now(tz=ZoneInfo(settings.timezone))
    goal = load_goal(settings)
    if goal.get("status") != "active":
        return

    plan = build_today_plan(connection, settings, user_id=user_id)
    reminders = _due_goal_reminders(goal=goal, plan=plan, now=now)
    for reminder_type, message in reminders:
        if has_sent_reminder(settings, reminder_type=reminder_type, target_date=now.date()):
            continue
        await context.bot.send_message(chat_id=settings.owner_chat_id, text=message)
        append_sent_reminder(
            settings,
            reminder_type=reminder_type,
            target_date=now.date(),
            detail=message.splitlines()[0],
        )
        append_audit_entry(
            connection,
            action="goal.reminder",
            target=reminder_type,
            outcome="ok",
            actor_chat_id=settings.owner_chat_id,
            detail=f"sent_at={now.strftime('%H:%M')}",
        )


def _today_schedule_lines(connection: Any, settings: Any, *, user_id: int) -> list[str]:
    zone = ZoneInfo(settings.timezone)
    today = datetime.now(tz=zone).date()
    start_dt = datetime.combine(today, time.min, tzinfo=zone)
    end_dt = start_dt + timedelta(days=1)
    rows = connection.execute(
        """
        SELECT start_ts, end_ts, label
        FROM schedule_events
        WHERE user_id = ? AND start_ts >= ? AND start_ts < ?
        ORDER BY start_ts ASC
        """,
        (user_id, int(start_dt.timestamp()), int(end_dt.timestamp())),
    ).fetchall()
    return [
        f"- {datetime.fromtimestamp(row['start_ts'], tz=zone).strftime('%H:%M')}-{datetime.fromtimestamp(row['end_ts'], tz=zone).strftime('%H:%M')} {row['label']}"
        for row in rows
    ]


def _due_goal_reminders(*, goal: dict[str, Any], plan: Any, now: datetime) -> list[tuple[str, str]]:
    reminder_plan = goal.get("reminder_plan", {})
    due: list[tuple[str, str]] = []

    training_time = reminder_plan.get("training_time")
    if training_time and plan.planned_training_day and _time_is_due(training_time, now):
        session_text = f"今天計畫：{plan.planned_session_label}" if plan.planned_session_label else "今天是計畫訓練日"
        due.append(
            (
                "training",
                "\n".join(
                    [
                        "訓練提醒",
                        session_text,
                        f"建議：{plan.training_recommendation}",
                    ]
                ),
            )
        )

    protein_time = reminder_plan.get("protein_time")
    if protein_time and _time_is_due(protein_time, now):
        due.append(
            (
                "protein",
                "\n".join(
                    [
                        "蛋白質提醒",
                        f"今日目標：{plan.protein_target_g or '-'} g",
                        plan.nutrition_focus,
                    ]
                ),
            )
        )

    sleep_time = reminder_plan.get("sleep_winddown_time")
    if sleep_time and _time_is_due(sleep_time, now):
        due.append(
            (
                "sleep_winddown",
                "\n".join(
                    [
                        "睡前提醒",
                        f"今晚目標睡眠：{plan.sleep_target_min or '-'} 分鐘",
                        plan.recovery_focus,
                    ]
                ),
            )
        )

    return due


def _time_is_due(target: str, now: datetime, *, grace_minutes: int = 5) -> bool:
    target_hour, target_minute = [int(part) for part in target.split(":")]
    current_minutes = now.hour * 60 + now.minute
    target_minutes = target_hour * 60 + target_minute
    return target_minutes <= current_minutes < target_minutes + grace_minutes
