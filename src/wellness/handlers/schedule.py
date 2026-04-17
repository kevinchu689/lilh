from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from wellness.db.repos.audit import append_audit_entry
from wellness.db.repos.schedule import insert_schedule_event, list_schedule_events
from wellness.domain.models import ScheduleEventCreate
from wellness.handlers.common import (
    contains_embedded_command,
    current_ts,
    ensure_user_id,
    get_connection,
    get_settings,
)
from wellness.handlers.guard import extract_chat_id, owner_only


BLOCK_RE = re.compile(r"^(?P<start>\d{2}:\d{2})-(?P<end>\d{2}:\d{2})\s+(?P<label>.+)$")


@owner_only("schedule.create")
async def handle_block_command(update: Any, context: Any) -> None:
    if contains_embedded_command(context.args):
        await update.message.reply_text("請把每個指令分開送出，不要把多個 /command 貼在同一則訊息。")
        return

    raw_text = " ".join(context.args).strip()
    match = BLOCK_RE.match(raw_text)
    if match is None:
        await update.message.reply_text("用法：/block 09:00-11:00 deep work")
        return

    settings = get_settings(context)
    zone = ZoneInfo(settings.timezone)
    today = datetime.now(tz=zone).date()
    start_dt = datetime.combine(today, _parse_clock(match.group("start")), tzinfo=zone)
    end_dt = datetime.combine(today, _parse_clock(match.group("end")), tzinfo=zone)
    if end_dt <= start_dt:
        end_dt += timedelta(days=1)

    event = ScheduleEventCreate(
        user_id=ensure_user_id(update, context),
        start_ts=int(start_dt.timestamp()),
        end_ts=int(end_dt.timestamp()),
        category="block",
        label=match.group("label").strip(),
        created_at=current_ts(),
    )
    event_id = insert_schedule_event(get_connection(context), event)
    append_audit_entry(
        get_connection(context),
        action="schedule.create",
        target=f"schedule_events:{event_id}",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=raw_text,
    )

    await update.message.reply_text(f"已新增時段 #{event_id}：{match.group('start')}-{match.group('end')}")


@owner_only("schedule.list")
async def handle_schedule_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    zone = ZoneInfo(settings.timezone)
    today = datetime.now(tz=zone).date()
    start_dt = datetime.combine(today, time.min, tzinfo=zone)
    end_dt = start_dt + timedelta(days=1)
    user_id = ensure_user_id(update, context)

    rows = list_schedule_events(
        get_connection(context),
        user_id=user_id,
        start_ts=int(start_dt.timestamp()),
        end_ts=int(end_dt.timestamp()),
    )
    if not rows:
        await update.message.reply_text("今天目前沒有行程。")
        return

    lines = ["今日行程："]
    for row in rows:
        start = datetime.fromtimestamp(row["start_ts"], tz=zone).strftime("%H:%M")
        end = datetime.fromtimestamp(row["end_ts"], tz=zone).strftime("%H:%M")
        lines.append(f"{start}-{end} {row['label']}")

    append_audit_entry(
        get_connection(context),
        action="schedule.list",
        target="schedule_events",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=f"listed {len(rows)} event(s)",
    )
    await update.message.reply_text("\n".join(lines))


def _parse_clock(value: str) -> time:
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))
