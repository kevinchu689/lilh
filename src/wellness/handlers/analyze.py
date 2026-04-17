from __future__ import annotations

import json
from typing import Any

from wellness.domain.analysis import build_goal_report
from wellness.egress.minimizer import minimize_for_egress
from wellness.handlers.common import ensure_user_id, get_connection, get_settings
from wellness.handlers.guard import owner_only


@owner_only("analysis.run")
async def handle_analyze_command(update: Any, context: Any) -> None:
    window = context.args[0].lower() if context.args else "week"
    days = {"week": 7, "month": 28}.get(window)
    if days is None:
        await update.message.reply_text("目前支援：/analyze week 或 /analyze month")
        return

    settings = get_settings(context)
    connection = get_connection(context)
    user_id = ensure_user_id(update, context)
    report = build_goal_report(
        connection,
        user_id=user_id,
        timezone_name=settings.timezone,
        period_days=days,
    )

    gateway = context.application.bot_data["gateway"]
    if settings.anthropic_api_key:
        try:
            analysis = gateway.send_goal_report(
                connection,
                actor_chat_id=settings.owner_chat_id,
                report=report,
            )
        except Exception as exc:
            await update.message.reply_text(f"分析呼叫失敗，先回傳本地摘要：{exc}")
            analysis = ""
        if analysis:
            await update.message.reply_text(analysis)
            return

    minimized = minimize_for_egress(report)
    await update.message.reply_text(
        "目前未設定外部分析或分析失敗，這是本地去識別化摘要：\n"
        f"```json\n{json.dumps(minimized, ensure_ascii=False, indent=2)}\n```",
        parse_mode="Markdown",
    )
