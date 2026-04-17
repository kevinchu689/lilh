from __future__ import annotations

from pathlib import Path
from typing import Any

from wellness.db.repos.audit import append_audit_entry
from wellness.db.repos.whoop import upsert_whoop_daily
from wellness.domain.parsers.whoop_csv import parse_whoop_csv
from wellness.handlers.common import current_ts, ensure_user_id, get_connection, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import ensure_state_layout


@owner_only("whoop.pending")
async def handle_import_whoop_command(update: Any, context: Any) -> None:
    chat_id = extract_chat_id(update)
    if chat_id is not None:
        _awaiting_chat_ids(context).add(chat_id)
    await update.message.reply_text(
        "請直接上傳 Whoop CSV。我會在本地解析後寫入資料庫，原始 CSV 解析完成就刪除。"
    )


@owner_only("whoop.import")
async def handle_whoop_document(update: Any, context: Any) -> None:
    message = getattr(update, "message", None)
    document = getattr(message, "document", None)
    chat_id = extract_chat_id(update)
    if message is None or document is None or chat_id is None:
        return

    should_import = _is_awaiting_upload(
        context, chat_id
    ) or _caption_requests_import(getattr(message, "caption", None))
    if not should_import:
        return

    settings = get_settings(context)
    ensure_state_layout(settings)
    connection = get_connection(context)
    imports_dir = Path(settings.data_dir) / "imports" / "whoop" / ".tmp"
    imports_dir.mkdir(parents=True, exist_ok=True)

    filename = getattr(document, "file_name", None) or "whoop.csv"
    if Path(filename).suffix.lower() != ".csv":
        _clear_waiting_upload(context, chat_id)
        append_audit_entry(
            connection,
            action="whoop.import",
            target=filename,
            outcome="error",
            actor_chat_id=chat_id,
            detail="rejected non-csv document",
        )
        await message.reply_text("這份檔案不是 CSV，請重新匯出 Whoop CSV 後再上傳。")
        return

    temp_path = imports_dir / f"{current_ts()}-{Path(filename).name}"
    try:
        telegram_file = await document.get_file()
        await telegram_file.download_to_drive(custom_path=str(temp_path))
        records = parse_whoop_csv(temp_path)
        if not records:
            raise ValueError("CSV 沒有可匯入的資料列")

        user_id = ensure_user_id(update, context)
        imported_at = current_ts()
        for record in records:
            upsert_whoop_daily(
                connection,
                user_id=user_id,
                imported_at=imported_at,
                record=record,
            )

        date_range = sorted(record.date.isoformat() for record in records)
        append_audit_entry(
            connection,
            action="whoop.import",
            target="whoop_daily",
            outcome="ok",
            actor_chat_id=chat_id,
            detail=f"rows={len(records)};from={date_range[0]};to={date_range[-1]};file={filename}",
        )
        await message.reply_text(
            f"Whoop 資料已匯入：{len(records)} 筆，期間 {date_range[0]} 到 {date_range[-1]}。"
        )
    except Exception as exc:
        append_audit_entry(
            connection,
            action="whoop.import",
            target=filename,
            outcome="error",
            actor_chat_id=chat_id,
            detail=str(exc),
        )
        await message.reply_text("Whoop CSV 匯入失敗，請確認檔案格式與欄位名稱後再試一次。")
    finally:
        _clear_waiting_upload(context, chat_id)
        temp_path.unlink(missing_ok=True)


def _awaiting_chat_ids(context: Any) -> set[int]:
    return context.application.bot_data.setdefault("awaiting_whoop_upload_chat_ids", set())


def _is_awaiting_upload(context: Any, chat_id: int) -> bool:
    return chat_id in _awaiting_chat_ids(context)


def _clear_waiting_upload(context: Any, chat_id: int) -> None:
    _awaiting_chat_ids(context).discard(chat_id)


def _caption_requests_import(caption: str | None) -> bool:
    if caption is None:
        return False
    first_token = caption.strip().split(maxsplit=1)[0] if caption.strip() else ""
    return first_token.startswith("/import_whoop")
