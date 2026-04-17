from __future__ import annotations

from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, extract_display_name, owner_only
from wellness.state.store import ensure_state_layout, load_profile, local_now, save_profile


PROFILE_FIELD_MAP = {
    "display_name": ("display_name", str),
    "height_cm": ("baseline.height_cm", float),
    "weight_kg": ("baseline.weight_kg", float),
    "body_fat_pct": ("baseline.body_fat_pct", float),
    "age": ("baseline.age", int),
    "sex": ("baseline.sex", str),
    "training_days_per_week": ("baseline.training_days_per_week", int),
}


@owner_only("profile.update")
async def handle_profile_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)
    payload = load_profile(settings)

    if not context.args or context.args[0] in {"show", "view"}:
        await update.message.reply_text(_render_profile(payload))
        return

    updates = _parse_updates(context.args)
    if not updates:
        await update.message.reply_text(
            "用法：/profile height_cm=176 weight_kg=78.2 body_fat_pct=18.5 age=35 sex=male training_days_per_week=4"
        )
        return

    for key, value in updates.items():
        target, caster = PROFILE_FIELD_MAP[key]
        _assign(payload, target, caster(value))

    payload["updated_at"] = local_now(settings).isoformat()
    payload["owner_chat_id"] = extract_chat_id(update)
    payload["display_name"] = payload.get("display_name") or extract_display_name(update)
    payload["preferences"]["language"] = settings.bot_language
    payload["preferences"]["timezone"] = settings.timezone
    save_profile(settings, payload)

    append_audit_entry(
        context.application.bot_data["db"],
        action="profile.update",
        target="profile/current.json",
        outcome="ok",
        actor_chat_id=extract_chat_id(update),
        detail=",".join(sorted(updates)),
    )
    await update.message.reply_text("已更新 profile。\n" + _render_profile(payload))


def _parse_updates(args: list[str]) -> dict[str, str]:
    tokens = args[1:] if args and args[0] == "set" else args
    updates: dict[str, str] = {}
    for token in tokens:
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        if key in PROFILE_FIELD_MAP and value:
            updates[key] = value
    return updates


def _assign(payload: dict[str, Any], dotted_key: str, value: Any) -> None:
    keys = dotted_key.split(".")
    cursor = payload
    for key in keys[:-1]:
        cursor = cursor[key]
    cursor[keys[-1]] = value


def _render_profile(payload: dict[str, Any]) -> str:
    baseline = payload["baseline"]
    return "\n".join(
        [
            "目前 profile：",
            f"名稱：{payload.get('display_name') or '-'}",
            f"身高：{_format_value(baseline.get('height_cm'), 'cm')}",
            f"體重：{_format_value(baseline.get('weight_kg'), 'kg')}",
            f"體脂：{_format_value(baseline.get('body_fat_pct'), '%')}",
            f"年齡：{baseline.get('age') or '-'}",
            f"性別：{baseline.get('sex') or '-'}",
            f"基線每週訓練天數：{baseline.get('training_days_per_week') or '-'}",
        ]
    )


def _format_value(value: Any, suffix: str) -> str:
    if value in {None, ""}:
        return "-"
    return f"{value}{suffix}"
