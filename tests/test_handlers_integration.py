from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import tempfile
from zoneinfo import ZoneInfo

import pytest

from wellness.db.connection import initialize_database
from wellness.handlers.check_in import (
    handle_check_in_command,
    handle_check_in_menu_callback,
    handle_check_in_menu_text,
)
from wellness.handlers.check_out import handle_check_out_command
from wellness.handlers.food import handle_food_command
from wellness.handlers.goal import handle_goal_command
from wellness.handlers.note import handle_note_command
from wellness.handlers.menu import handle_menu_callback, handle_menu_command
from wellness.handlers.profile import handle_profile_command
from wellness.handlers.schedule import handle_block_command, handle_schedule_command
from wellness.handlers.today import handle_today_command
from wellness.handlers.training_quality import handle_training_quality_command
from wellness.handlers.whoop import handle_import_whoop_command, handle_whoop_document
from wellness.handlers.workout import handle_lift_command
from wellness.scheduler.jobs import (
    evening_checkout_prompt_job,
    goal_reminder_dispatch_job,
    morning_today_plan_job,
)


class FakeMessage:
    def __init__(
        self,
        chat_id: int,
        *,
        text: str | None = None,
        document: object | None = None,
        caption: str | None = None,
    ) -> None:
        self.chat = SimpleNamespace(id=chat_id)
        self.text = text
        self.document = document
        self.caption = caption
        self.replies: list[str] = []

    async def reply_text(self, text: str, **_: object) -> None:
        self.replies.append(text)


class FakeCallbackQuery:
    def __init__(self, data: str) -> None:
        self.data = data
        self.edits: list[str] = []
        self.answered = False

    async def answer(self) -> None:
        self.answered = True

    async def edit_message_text(self, text: str, **_: object) -> None:
        self.edits.append(text)


class FakeUpdate:
    def __init__(
        self,
        chat_id: int,
        username: str = "owner",
        *,
        text: str | None = None,
        document: object | None = None,
        caption: str | None = None,
        callback_query: FakeCallbackQuery | None = None,
    ) -> None:
        self.effective_chat = SimpleNamespace(id=chat_id)
        self.effective_user = SimpleNamespace(username=username, full_name=username)
        self.message = None if callback_query is not None else FakeMessage(chat_id, text=text, document=document, caption=caption)
        self.callback_query = callback_query


class FakeTelegramFile:
    def __init__(self, content: str) -> None:
        self.content = content

    async def download_to_drive(self, custom_path: str) -> str:
        Path(custom_path).write_text(self.content, encoding="utf-8")
        return custom_path


class FakeDocument:
    def __init__(self, *, file_name: str, content: str) -> None:
        self.file_name = file_name
        self._file = FakeTelegramFile(content)

    async def get_file(self) -> FakeTelegramFile:
        return self._file


class FakeBot:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []

    async def send_message(self, *, chat_id: int, text: str) -> None:
        self.messages.append({"chat_id": chat_id, "text": text})


def build_context(connection: sqlite3.Connection, *, args: list[str], owner_chat_id: int = 123) -> SimpleNamespace:
    data_dir = Path(tempfile.mkdtemp(prefix="wellness-test-"))
    settings = SimpleNamespace(
        owner_chat_id=owner_chat_id,
        timezone="Asia/Taipei",
        bot_language="zh-TW",
        anthropic_api_key=None,
        max_egress_payload_bytes=8192,
        session_pin=None,
        data_dir=data_dir,
    )
    application = SimpleNamespace(
        bot_data={
            "settings": settings,
            "db": connection,
            "gateway": None,
            "locked": False,
            "panic_mode": False,
        }
    )
    return SimpleNamespace(args=args, application=application)


def build_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "wellness"
        / "db"
        / "migrations"
        / "0001_initial.sql"
    )
    initialize_database(connection, migration_path)
    return connection


@pytest.mark.asyncio
async def test_food_handler_persists_meal() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=["200g", "雞胸肉"])

    await handle_food_command(update, context)

    meal = connection.execute("SELECT description, source FROM meals").fetchone()
    assert meal is not None
    assert meal["description"] == "200g 雞胸肉"
    assert meal["source"] == "text"
    assert "已記錄餐食" in update.message.replies[0]


@pytest.mark.asyncio
async def test_lift_handler_persists_workout_and_sets() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=["BenchPress", "3x8", "@60kg"])

    await handle_lift_command(update, context)

    workout = connection.execute("SELECT category, notes FROM workouts").fetchone()
    sets_count = connection.execute("SELECT COUNT(*) AS count FROM workout_sets").fetchone()
    assert workout is not None
    assert workout["category"] == "lift"
    assert workout["notes"] == "BenchPress 3x8 @60kg"
    assert sets_count["count"] == 3
    assert "已記錄訓練" in update.message.replies[0]


@pytest.mark.asyncio
async def test_block_and_schedule_handlers_round_trip_event() -> None:
    connection = build_connection()
    create_update = FakeUpdate(chat_id=123)
    create_context = build_context(connection, args=["09:00-11:00", "deep", "work"])

    await handle_block_command(create_update, create_context)

    list_update = FakeUpdate(chat_id=123)
    list_context = build_context(connection, args=[])
    await handle_schedule_command(list_update, list_context)

    event = connection.execute("SELECT label, category FROM schedule_events").fetchone()
    assert event is not None
    assert event["label"] == "deep work"
    assert event["category"] == "block"
    assert "今日行程" in list_update.message.replies[0]
    assert "deep work" in list_update.message.replies[0]


@pytest.mark.asyncio
async def test_non_owner_is_denied_and_no_data_is_written() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=999)
    context = build_context(connection, args=["200g", "雞胸肉"], owner_chat_id=123)

    await handle_food_command(update, context)

    assert connection.execute("SELECT COUNT(*) AS count FROM meals").fetchone()["count"] == 0
    audit = connection.execute("SELECT outcome, target FROM audit_log").fetchone()
    assert audit is not None
    assert audit["outcome"] == "denied"
    assert audit["target"] == "owner_only_guard"


@pytest.mark.asyncio
async def test_locked_session_blocks_mutating_handlers() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=["200g", "雞胸肉"])
    context.application.bot_data["locked"] = True

    await handle_food_command(update, context)

    assert connection.execute("SELECT COUNT(*) AS count FROM meals").fetchone()["count"] == 0
    assert "目前已上鎖" in update.message.replies[0]


@pytest.mark.asyncio
async def test_food_handler_rejects_embedded_second_command() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=["200g", "雞胸肉", "/lift", "BenchPress", "3x8", "@60kg"])

    await handle_food_command(update, context)

    assert connection.execute("SELECT COUNT(*) AS count FROM meals").fetchone()["count"] == 0
    assert "每個指令分開送出" in update.message.replies[0]


@pytest.mark.asyncio
async def test_profile_handler_persists_current_profile_json() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123, username="kevin")
    context = build_context(
        connection,
        args=[
            "height_cm=176",
            "weight_kg=78.2",
            "body_fat_pct=18.5",
            "age=35",
            "sex=male",
            "training_days_per_week=4",
        ],
    )

    await handle_profile_command(update, context)

    profile_path = context.application.bot_data["settings"].data_dir / "profile" / "current.json"
    assert profile_path.exists()
    payload = profile_path.read_text(encoding="utf-8")
    assert '"height_cm": 176.0' in payload
    assert '"weight_kg": 78.2' in payload
    assert '"training_days_per_week": 4' in payload
    assert "已更新 profile" in update.message.replies[0]


@pytest.mark.asyncio
async def test_goal_handler_persists_goal_template_fields() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "cycle_name=cut_v1",
            "target_weight_kg=75",
            "target_body_fat_pct=16",
            "protein_target_g=160",
            "sleep_target_min=450",
            "training_days_per_week=4",
            "start_date=2026-04-16",
            "end_date=2026-06-16",
        ],
    )

    await handle_goal_command(update, context)

    goal_path = context.application.bot_data["settings"].data_dir / "goals" / "current.json"
    payload = goal_path.read_text(encoding="utf-8")
    assert '"type": "fat_loss"' in payload
    assert '"cycle_name": "cut_v1"' in payload
    assert '"goal_priority_model"' in payload
    assert '"metric": "weight_kg"' in payload
    assert '"metric": "protein_g"' in payload
    assert '"metric": "training_sessions_per_week"' in payload
    assert "已更新 active goal" in update.message.replies[0]


@pytest.mark.asyncio
async def test_goal_handler_persists_training_structure_and_reminder_plan() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "training_split=upper_lower",
            "training_priority=hypertrophy",
            "preferred_training_days=mon,wed,fri",
            "session_labels=upper_a,lower_a,upper_b",
            "preferred_training_time=18:30",
            "workout_reminder_time=18:00",
            "protein_reminder_time=20:30",
            "sleep_winddown_time=23:00",
        ],
    )

    await handle_goal_command(update, context)

    goal_path = context.application.bot_data["settings"].data_dir / "goals" / "current.json"
    payload = goal_path.read_text(encoding="utf-8")
    assert '"split": "upper_lower"' in payload
    assert '"priority": "hypertrophy"' in payload
    assert '"preferred_days": [' in payload
    assert '"training_time": "18:00"' in payload
    assert '"protein_time": "20:30"' in payload
    assert '"sleep_winddown_time": "23:00"' in payload


@pytest.mark.asyncio
async def test_goal_handler_can_clear_fixed_training_time_and_reminder() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=[
            "preferred_training_time=18:30",
            "workout_reminder_time=18:00",
            "sleep_winddown_time=23:00",
        ],
    )

    await handle_goal_command(update, context)

    clear_context = build_context(
        connection,
        args=[
            "preferred_training_time=unscheduled",
            "workout_reminder_time=off",
        ],
    )
    clear_context.application.bot_data["settings"].data_dir = context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, clear_context)

    goal_path = clear_context.application.bot_data["settings"].data_dir / "goals" / "current.json"
    payload = goal_path.read_text(encoding="utf-8")
    assert '"preferred_time": null' in payload
    assert '"training_time": null' in payload
    assert "偏好訓練時間：不固定 / 未設定" in update.message.replies[-1]
    assert "訓練提醒：不提醒" in update.message.replies[-1]


@pytest.mark.asyncio
async def test_goal_handler_accepts_freeform_description() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=[
            "我想在8週內減脂到75kg，",
            "每週練4天，",
            "上下身 split，",
            "週一週三週五週六訓練，",
            "蛋白質160g，",
            "睡眠7.5小時，",
            "18:30訓練，",
            "23:00提醒我睡覺。",
        ],
    )

    await handle_goal_command(update, context)

    goal_path = context.application.bot_data["settings"].data_dir / "goals" / "current.json"
    payload = goal_path.read_text(encoding="utf-8")
    assert '"type": "fat_loss"' in payload
    assert '"target_weight_kg"' in payload or '"metric": "weight_kg"' in payload
    assert '"split": "upper_lower"' in payload
    assert '"training_types": [' in payload
    assert '"preferred_days": [' in payload
    assert '"preferred_time": "18:30"' in payload
    assert '"sleep_winddown_time": "23:00"' in payload
    assert "已從自然語言轉成 active goal" in update.message.replies[-1]


@pytest.mark.asyncio
async def test_note_handler_creates_and_lists_active_notes() -> None:
    connection = build_connection()
    create_update = FakeUpdate(chat_id=123)
    create_context = build_context(
        connection,
        args=["category=recovery", "hours=18", "tags=sleep,fatigue", "昨晚只睡", "4", "小時"],
    )

    await handle_note_command(create_update, create_context)

    note_path = context_path = create_context.application.bot_data["settings"].data_dir / "notes"
    files = list(note_path.glob("*.jsonl"))
    assert files
    content = files[0].read_text(encoding="utf-8")
    assert "昨晚只睡 4 小時" in content

    list_update = FakeUpdate(chat_id=123)
    list_context = build_context(connection, args=["list"])
    list_context.application.bot_data["settings"].data_dir = create_context.application.bot_data["settings"].data_dir

    await handle_note_command(list_update, list_context)

    assert "目前有效中的 notes" in list_update.message.replies[0]
    assert "昨晚只睡 4 小時" in list_update.message.replies[0]


@pytest.mark.asyncio
async def test_menu_command_renders_root_menu() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=[])

    await handle_menu_command(update, context)

    assert "Lilh 功能選單" in update.message.replies[0]
    assert "最常用的主流程" in update.message.replies[0]
    assert "/check_in" in update.message.replies[0]


@pytest.mark.asyncio
async def test_menu_callback_renders_section_and_close() -> None:
    connection = build_connection()
    context = build_context(connection, args=[])

    section_query = FakeCallbackQuery("botmenu:section:logging")
    await handle_menu_callback(FakeUpdate(chat_id=123, callback_query=section_query), context)
    assert "Logging" in section_query.edits[-1]
    assert "/training_quality" in section_query.edits[-1]

    close_query = FakeCallbackQuery("botmenu:close")
    await handle_menu_callback(FakeUpdate(chat_id=123, callback_query=close_query), context)
    assert "已關閉功能選單" in close_query.edits[-1]


@pytest.mark.asyncio
async def test_check_in_handler_persists_and_lists_recent_checkins() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=[
            "weight_kg=78.2",
            "sleep_hours=6.5",
            "fatigue=4",
            "stress=5",
            "soreness_area=legs",
            "training=wing_chun,f45",
            "今天行程偏滿",
        ],
    )

    await handle_check_in_command(update, context)

    checkin_path = context.application.bot_data["settings"].data_dir / "checkins"
    files = list(checkin_path.glob("*.jsonl"))
    assert files
    content = files[0].read_text(encoding="utf-8")
    assert '"weight_kg": 78.2' in content
    assert '"sleep_hours": 6.5' in content
    assert '"training_commitments": ["wing_chun", "f45"]' in content or '"training_commitments": ["wing_chun", "f45"]'.replace(" ", "") in content.replace(" ", "")

    list_update = FakeUpdate(chat_id=123)
    list_context = build_context(connection, args=["list"])
    list_context.application.bot_data["settings"].data_dir = context.application.bot_data["settings"].data_dir
    await handle_check_in_command(list_update, list_context)

    assert "最近的 check-ins" in list_update.message.replies[0]
    assert "詠春, F45" in list_update.message.replies[0]


@pytest.mark.asyncio
async def test_check_in_handler_starts_menu_when_no_args() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=[])

    await handle_check_in_command(update, context)

    assert "check-in 精靈" in update.message.replies[0]
    assert "1/8 選今天還是補昨天" in update.message.replies[0]


@pytest.mark.asyncio
async def test_check_in_menu_flow_can_persist_checkin() -> None:
    connection = build_connection()
    context = build_context(connection, args=[])

    start_update = FakeUpdate(chat_id=123)
    await handle_check_in_command(start_update, context)

    callback_sequence = [
        "checkinmenu:set:target_date:today",
        "checkinmenu:set:sleep_hours:7",
        "checkinmenu:set:fatigue:4",
        "checkinmenu:set:stress:6",
        "checkinmenu:set:soreness_area:legs",
        "checkinmenu:toggle:training_commitments:wing_chun",
        "checkinmenu:next:training_commitments",
        "checkinmenu:input:weight_kg",
    ]
    last_query: FakeCallbackQuery | None = None
    for item in callback_sequence:
        last_query = FakeCallbackQuery(item)
        await handle_check_in_menu_callback(FakeUpdate(chat_id=123, callback_query=last_query), context)

    assert last_query is not None
    assert "請直接輸入今天體重" in last_query.edits[-1]

    weight_update = FakeUpdate(chat_id=123, text="78.4")
    await handle_check_in_menu_text(weight_update, context)
    assert "8/8 要不要補一句說明" in weight_update.message.replies[-1]

    note_query = FakeCallbackQuery("checkinmenu:input:note")
    await handle_check_in_menu_callback(FakeUpdate(chat_id=123, callback_query=note_query), context)
    assert "請直接輸入一句補充" in note_query.edits[-1]

    note_update = FakeUpdate(chat_id=123, text="今天行程很滿")
    await handle_check_in_menu_text(note_update, context)
    assert "請確認這份今日狀態" in note_update.message.replies[-1]

    confirm_query = FakeCallbackQuery("checkinmenu:confirm")
    await handle_check_in_menu_callback(FakeUpdate(chat_id=123, callback_query=confirm_query), context)

    checkin_path = context.application.bot_data["settings"].data_dir / "checkins"
    files = list(checkin_path.glob("*.jsonl"))
    assert files
    content = files[0].read_text(encoding="utf-8")
    assert '"weight_kg": 78.4' in content
    assert '"sleep_hours": 7.0' in content
    assert '"fatigue": 4' in content
    assert '"stress": 6' in content
    assert '"soreness_area": "legs"' in content
    assert '"training_commitments": ["wing_chun"]' in content or '"training_commitments":["wing_chun"]' in content.replace(" ", "")
    assert "今天行程很滿" in content
    assert "已記錄 check-in" in confirm_query.edits[-1]


@pytest.mark.asyncio
async def test_check_out_handler_persists_and_lists_recent_checkouts() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=["training=yes", "nutrition=partial", "sleep=yes", "blocker=work", "今天被會議切碎"],
    )

    await handle_check_out_command(update, context)

    checkout_path = context.application.bot_data["settings"].data_dir / "checkouts"
    files = list(checkout_path.glob("*.jsonl"))
    assert files
    content = files[0].read_text(encoding="utf-8")
    assert '"training_status": "yes"' in content
    assert '"nutrition_status": "partial"' in content
    assert "今天被會議切碎" in content

    list_update = FakeUpdate(chat_id=123)
    list_context = build_context(connection, args=["list"])
    list_context.application.bot_data["settings"].data_dir = context.application.bot_data["settings"].data_dir
    await handle_check_out_command(list_update, list_context)

    assert "最近的 check-outs" in list_update.message.replies[0]
    assert "訓練=yes" in list_update.message.replies[0]


@pytest.mark.asyncio
async def test_training_quality_handler_persists_and_lists_recent_rows() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=[
            "session=wing_chun",
            "quality=3",
            "stimulus=medium",
            "fatigue=high",
            "focus=capability",
            "今天輸出很多但肌肥大刺激有限",
        ],
    )

    await handle_training_quality_command(update, context)

    target_dir = context.application.bot_data["settings"].data_dir / "training_quality"
    files = list(target_dir.glob("*.jsonl"))
    assert files
    content = files[0].read_text(encoding="utf-8")
    assert '"session_type": "wing_chun"' in content
    assert '"quality_score": 3' in content
    assert '"stimulus": "medium"' in content
    assert '"fatigue_cost": "high"' in content
    assert "今天輸出很多但肌肥大刺激有限" in content
    assert "已記錄訓練品質" in update.message.replies[0]

    list_update = FakeUpdate(chat_id=123)
    list_context = build_context(connection, args=["list"])
    list_context.application.bot_data["settings"].data_dir = context.application.bot_data["settings"].data_dir

    await handle_training_quality_command(list_update, list_context)

    assert "最近的訓練品質紀錄" in list_update.message.replies[0]
    assert "詠春" in list_update.message.replies[0]
    assert "疲勞成本=高" in list_update.message.replies[0]


@pytest.mark.asyncio
async def test_today_handler_prefers_goal_training_days_over_profile_baseline() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "protein_target_g=160",
            "sleep_target_min=450",
            "training_days_per_week=2",
            f"preferred_training_days={datetime.now(tz=ZoneInfo('Asia/Taipei')).strftime('%a').lower()[:3]}",
            "session_labels=upper_a",
            "workout_reminder_time=18:00",
        ],
    )
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "本週訓練目標：2天（來源：goal）" in reply
    assert "今日訓練排程：upper_a（今天是計畫訓練日）" in reply
    assert "今日提醒節點：18:00 訓練提醒" in reply
    assert "今日 check-in：未記錄" in reply
    assert "check-in 補救：" in reply
    assert "今天至少吃到 160 g 蛋白質" in reply
    assert "昨晚 check-out：未記錄" in reply
    assert "補救任務：" in reply


@pytest.mark.asyncio
async def test_today_handler_falls_back_to_profile_training_days_when_goal_missing_target() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=maintenance", "protein_target_g=140"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "本週訓練目標：4天（來源：profile baseline）" in reply


@pytest.mark.asyncio
async def test_today_handler_shows_whoop_freshness_level_a_for_recent_data() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=maintenance", "protein_target_g=140"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 72, 60, 50, 90, 430, 12.0, 8000, 1, 'hash-a')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "Whoop 新鮮度：A 新鮮" in reply


@pytest.mark.asyncio
async def test_today_handler_marks_whoop_incomplete_when_sleep_columns_missing() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=maintenance", "protein_target_g=140"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 72, 60, 50, NULL, NULL, 12.0, 8000, 1, 'hash-a-incomplete')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "Whoop 完整度：只有 physiological_cycles，缺 sleep 欄位" in reply
    assert "資料可信度：中" in reply
    assert "缺少睡眠欄位" in reply


@pytest.mark.asyncio
async def test_today_handler_shortens_plan_when_yesterday_blocked_by_work() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=fat_loss", "protein_target_g=160", "sleep_target_min=450"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    checkout_context = build_context(
        connection,
        args=["yesterday", "training=no", "nutrition=partial", "sleep=yes", "blocker=work", "昨天被會議切碎"],
    )
    checkout_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_check_out_command(update, checkout_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 78, 63, 48, 92, 455, 12.0, 8000, 1, 'hash-work')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "昨晚 check-out：已記錄（訓練=no，飲食=partial，睡前準備=yes，阻礙=work）" in reply
    assert "今天把訓練縮成 20-30 分鐘的最小版本" in reply
    assert "先完成 20-30 分鐘的最小版本訓練" in reply


@pytest.mark.asyncio
async def test_today_handler_switches_to_recovery_when_yesterday_fatigue() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=maintenance", "protein_target_g=140", "sleep_target_min=450"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    checkout_context = build_context(
        connection,
        args=["yesterday", "training=partial", "nutrition=yes", "sleep=no", "blocker=fatigue", "昨天整天很累"],
    )
    checkout_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_check_out_command(update, checkout_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 80, 65, 47, 90, 460, 10.0, 7800, 1, 'hash-fatigue')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "決策燈號：紅燈" in reply
    assert "今日狀態：紅燈：適合恢復" in reply
    assert "今天以恢復或非常輕的維持量為主，不安排衝強度。" in reply
    assert "昨晚睡前準備沒有守住" in reply


@pytest.mark.asyncio
async def test_today_handler_downshifts_when_yesterday_training_quality_was_fatigue_heavy() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    today_code = datetime.now(tz=ZoneInfo("Asia/Taipei")).strftime("%a").lower()[:3]
    goal_context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "protein_target_g=160",
            "sleep_target_min=450",
            "training_days_per_week=4",
            f"preferred_training_days={today_code}",
            "session_labels=upper_a",
        ],
    )
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    quality_context = build_context(
        connection,
        args=[
            "yesterday",
            "session=wing_chun",
            "quality=2",
            "stimulus=low",
            "fatigue=high",
            "focus=capability",
            "昨天輸出很多但收益有限",
        ],
    )
    quality_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_training_quality_command(update, quality_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 82, 66, 47, 91, 455, 11.0, 7800, 1, 'hash-training-quality')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "昨天訓練品質：已記錄（詠春，品質=2/5，刺激=低，疲勞成本=高）" in reply
    assert "昨天那堂課疲勞成本偏高、收益有限" in reply


@pytest.mark.asyncio
async def test_today_handler_uses_today_checkin_for_red_light_decision() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    today_code = datetime.now(tz=ZoneInfo("Asia/Taipei")).strftime("%a").lower()[:3]
    goal_context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "protein_target_g=160",
            "sleep_target_min=450",
            "training_days_per_week=4",
            f"preferred_training_days={today_code}",
            "session_labels=upper_a",
        ],
    )
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 82, 66, 47, 91, 455, 11.0, 7800, 1, 'hash-checkin-red')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    checkin_context = build_context(
        connection,
        args=[
            "weight_kg=78.0",
            "sleep_hours=5.2",
            "fatigue=8",
            "stress=8",
            "training=wing_chun",
            "今天工時很長",
        ],
    )
    checkin_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_check_in_command(update, checkin_context)

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "決策燈號：紅燈" in reply
    assert "今日 check-in：已記錄" in reply
    assert "今天有詠春安排。" in reply
    assert "今天以恢復或非常輕的維持量為主，不安排衝強度。" in reply
    assert "主觀疲勞 8/10" in reply


@pytest.mark.asyncio
async def test_today_handler_avoids_extra_volume_on_capability_output_day_when_aesthetic_first() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    today_code = datetime.now(tz=ZoneInfo("Asia/Taipei")).strftime("%a").lower()[:3]
    fallback_days = ["mon", "wed", "sat"]
    preferred_days = ",".join(day for day in fallback_days if day != today_code) or "sun"

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "protein_target_g=160",
            "sleep_target_min=450",
            "training_days_per_week=4",
            f"preferred_training_days={preferred_days}",
            "goal_priority_order=aesthetic,capability,body_size",
        ],
    )
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, ?, 80, 64, 47, 92, 460, 11.0, 7900, 1, 'hash-priority')
        """,
        (user_id, today_iso),
    )
    connection.commit()

    checkin_context = build_context(
        connection,
        args=[
            "sleep_hours=7.2",
            "fatigue=3",
            "stress=4",
            "training=wing_chun",
        ],
    )
    checkin_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_check_in_command(update, checkin_context)

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "目標優先序：體態 > 表現 > 體積" in reply
    assert "今天已有能力型輸出安排，不再額外堆訓練量" in reply
    assert "目前優先序是體態 > 表現 > 體積" in reply


@pytest.mark.asyncio
async def test_today_handler_shows_whoop_freshness_level_c_for_stale_data() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=maintenance", "protein_target_g=140"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    user_id = connection.execute("SELECT id FROM users WHERE telegram_id = 123").fetchone()["id"]
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id, date, recovery_score, hrv_ms, rhr_bpm, sleep_performance,
            sleep_total_min, day_strain, kilojoules, imported_at, source_hash
        ) VALUES (?, '2026-04-10', 72, 60, 50, 90, 430, 12.0, 8000, 1, 'hash-c')
        """,
        (user_id,),
    )
    connection.commit()

    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(update, today_context)

    reply = update.message.replies[-1]
    assert "Whoop 新鮮度：C 過期" in reply
    assert "資料可信度：低" in reply


@pytest.mark.asyncio
async def test_morning_today_plan_job_pushes_today_plan_and_schedule() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(connection, args=["type=fat_loss", "protein_target_g=160", "training_days_per_week=2"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    block_context = build_context(connection, args=["09:00-11:00", "deep", "work"])
    block_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_block_command(update, block_context)

    fake_bot = FakeBot()
    job_context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "settings": profile_context.application.bot_data["settings"],
                "db": connection,
                "gateway": None,
                "locked": False,
                "panic_mode": False,
            }
        ),
        bot=fake_bot,
    )

    await morning_today_plan_job(job_context)

    assert len(fake_bot.messages) == 1
    text = fake_bot.messages[0]["text"]
    assert isinstance(text, str)
    assert "Today Plan" in text
    assert "今日行程" in text
    assert "deep work" in text


@pytest.mark.asyncio
async def test_evening_checkout_prompt_job_pushes_when_today_not_logged() -> None:
    connection = build_connection()
    context = build_context(connection, args=[])
    fake_bot = FakeBot()
    job_context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "settings": context.application.bot_data["settings"],
                "db": connection,
                "gateway": None,
                "locked": False,
                "panic_mode": False,
            }
        ),
        bot=fake_bot,
    )

    await evening_checkout_prompt_job(job_context)

    assert len(fake_bot.messages) == 1
    text = fake_bot.messages[0]["text"]
    assert isinstance(text, str)
    assert "睡前 check-out" in text
    assert "/check_out training=yes" in text


@pytest.mark.asyncio
async def test_evening_checkout_prompt_job_skips_when_today_already_logged() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(
        connection,
        args=["training=yes", "nutrition=yes", "sleep=yes", "blocker=none"],
    )
    await handle_check_out_command(update, context)

    fake_bot = FakeBot()
    job_context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "settings": context.application.bot_data["settings"],
                "db": connection,
                "gateway": None,
                "locked": False,
                "panic_mode": False,
            }
        ),
        bot=fake_bot,
    )

    await evening_checkout_prompt_job(job_context)

    assert fake_bot.messages == []


@pytest.mark.asyncio
async def test_goal_reminder_dispatch_job_sends_training_and_sleep_once() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    today_code = datetime.now(tz=ZoneInfo("Asia/Taipei")).strftime("%a").lower()[:3]
    current_time = datetime.now(tz=ZoneInfo("Asia/Taipei")).strftime("%H:%M")

    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(update, profile_context)

    goal_context = build_context(
        connection,
        args=[
            "type=fat_loss",
            "protein_target_g=160",
            "sleep_target_min=450",
            "training_days_per_week=4",
            f"preferred_training_days={today_code}",
            "session_labels=upper_a",
            f"workout_reminder_time={current_time}",
            f"sleep_winddown_time={current_time}",
        ],
    )
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(update, goal_context)

    fake_bot = FakeBot()
    job_context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "settings": profile_context.application.bot_data["settings"],
                "db": connection,
                "gateway": None,
                "locked": False,
                "panic_mode": False,
            }
        ),
        bot=fake_bot,
    )

    await goal_reminder_dispatch_job(job_context)
    await goal_reminder_dispatch_job(job_context)

    assert len(fake_bot.messages) == 2
    assert "訓練提醒" in str(fake_bot.messages[0]["text"])
    assert "睡前提醒" in str(fake_bot.messages[1]["text"])


@pytest.mark.asyncio
async def test_import_whoop_command_sets_waiting_flag() -> None:
    connection = build_connection()
    update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=[])

    await handle_import_whoop_command(update, context)

    assert 123 in context.application.bot_data["awaiting_whoop_upload_chat_ids"]
    assert "請直接上傳 Whoop CSV" in update.message.replies[0]


@pytest.mark.asyncio
async def test_whoop_document_imports_rows_after_command() -> None:
    connection = build_connection()
    prompt_update = FakeUpdate(chat_id=123)
    context = build_context(connection, args=[])

    await handle_import_whoop_command(prompt_update, context)

    csv_content = "\n".join(
        [
            "Date,Recovery Score,HRV,RHR,Sleep Performance,Sleep Total,Strain,Kilojoules",
            "2026-04-16,71,58,49,88,425,12.5,7800",
            "2026-04-17,76,61,48,92,455,13.1,8100",
        ]
    )
    upload_update = FakeUpdate(
        chat_id=123,
        document=FakeDocument(file_name="whoop-export.csv", content=csv_content),
    )

    await handle_whoop_document(upload_update, context)

    rows = connection.execute(
        "SELECT date, recovery_score, hrv_ms FROM whoop_daily ORDER BY date ASC"
    ).fetchall()
    assert len(rows) == 2
    assert rows[0]["date"] == "2026-04-16"
    assert rows[1]["recovery_score"] == 76
    assert rows[1]["hrv_ms"] == 61
    assert 123 not in context.application.bot_data["awaiting_whoop_upload_chat_ids"]
    assert "Whoop 資料已匯入：2 筆" in upload_update.message.replies[0]


@pytest.mark.asyncio
async def test_whoop_document_with_caption_updates_today_freshness() -> None:
    connection = build_connection()
    profile_update = FakeUpdate(chat_id=123)
    profile_context = build_context(connection, args=["training_days_per_week=4", "height_cm=176", "weight_kg=78"])
    await handle_profile_command(profile_update, profile_context)

    goal_context = build_context(connection, args=["type=maintenance", "protein_target_g=140"])
    goal_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_goal_command(profile_update, goal_context)

    today_iso = datetime.now(tz=ZoneInfo("Asia/Taipei")).date().isoformat()
    csv_content = "\n".join(
        [
            "date,recovery_score,hrv_ms,rhr_bpm,sleep_performance,sleep_total_min,day_strain,kilojoules",
            f"{today_iso},74,62,47,91,450,11.8,7900",
        ]
    )
    upload_update = FakeUpdate(
        chat_id=123,
        document=FakeDocument(file_name="daily.csv", content=csv_content),
        caption="/import_whoop",
    )
    upload_context = build_context(connection, args=[])
    upload_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir

    await handle_whoop_document(upload_update, upload_context)

    today_update = FakeUpdate(chat_id=123)
    today_context = build_context(connection, args=[])
    today_context.application.bot_data["settings"].data_dir = profile_context.application.bot_data["settings"].data_dir
    await handle_today_command(today_update, today_context)

    reply = today_update.message.replies[-1]
    assert "Whoop 新鮮度：A 新鮮" in reply
    assert "資料可信度：高" in reply


@pytest.mark.asyncio
async def test_whoop_physiological_cycles_style_csv_derives_date_from_end() -> None:
    connection = build_connection()
    csv_content = "\n".join(
        [
            "end,score.recovery_score,score.resting_heart_rate,score.hrv_rmssd_milli,score.strain,score.kilojoule",
            "2026-04-17T08:15:00Z,78,49,63.2,12.6,8050",
        ]
    )
    upload_update = FakeUpdate(
        chat_id=123,
        document=FakeDocument(file_name="physiological_cycles.csv", content=csv_content),
        caption="/import_whoop",
    )
    upload_context = build_context(connection, args=[])

    await handle_whoop_document(upload_update, upload_context)

    row = connection.execute(
        """
        SELECT date, recovery_score, rhr_bpm, hrv_ms, day_strain, kilojoules
        FROM whoop_daily
        ORDER BY date DESC
        LIMIT 1
        """
    ).fetchone()
    assert row is not None
    assert row["date"] == "2026-04-17"
    assert row["recovery_score"] == 78
    assert row["rhr_bpm"] == 49
    assert row["day_strain"] == 12.6
    assert row["kilojoules"] == 8050


@pytest.mark.asyncio
async def test_whoop_sparse_uploads_merge_without_erasing_existing_fields() -> None:
    connection = build_connection()
    context = build_context(connection, args=[])

    cycle_csv = "\n".join(
        [
            "end,score.recovery_score,score.resting_heart_rate,score.hrv_rmssd_milli,score.strain",
            "2026-04-17T08:15:00Z,78,49,63.2,12.6",
        ]
    )
    cycle_update = FakeUpdate(
        chat_id=123,
        document=FakeDocument(file_name="physiological_cycles.csv", content=cycle_csv),
        caption="/import_whoop",
    )
    await handle_whoop_document(cycle_update, context)

    sleep_csv = "\n".join(
        [
            "end,score.sleep_performance_percentage,score.stage_summary.total_in_bed_time_milli,score.stage_summary.total_awake_time_milli,score.stage_summary.total_no_data_time_milli",
            "2026-04-17T08:15:00Z,91,28800000,1800000,0",
        ]
    )
    sleep_update = FakeUpdate(
        chat_id=123,
        document=FakeDocument(file_name="sleeps.csv", content=sleep_csv),
        caption="/import_whoop",
    )
    await handle_whoop_document(sleep_update, context)

    row = connection.execute(
        """
        SELECT recovery_score, rhr_bpm, hrv_ms, day_strain, sleep_performance, sleep_total_min
        FROM whoop_daily
        WHERE date = '2026-04-17'
        """
    ).fetchone()
    assert row is not None
    assert row["recovery_score"] == 78
    assert row["rhr_bpm"] == 49
    assert row["hrv_ms"] == 63.2
    assert row["day_strain"] == 12.6
    assert row["sleep_performance"] == 91
    assert row["sleep_total_min"] == 450


@pytest.mark.asyncio
async def test_whoop_import_infers_date_from_unmapped_date_column_value() -> None:
    connection = build_connection()
    csv_content = "\n".join(
        [
            "calendar_label,Recovery Score,RHR,Sleep Performance,Strain",
            "2026-04-17,78,49,91,12.6",
        ]
    )
    upload_update = FakeUpdate(
        chat_id=123,
        document=FakeDocument(file_name="physiological_cycles.csv", content=csv_content),
        caption="/import_whoop",
    )
    upload_context = build_context(connection, args=[])

    await handle_whoop_document(upload_update, upload_context)

    row = connection.execute(
        """
        SELECT date, recovery_score, rhr_bpm, sleep_performance, day_strain
        FROM whoop_daily
        ORDER BY date DESC
        LIMIT 1
        """
    ).fetchone()
    assert row is not None
    assert row["date"] == "2026-04-17"
    assert row["recovery_score"] == 78
    assert row["rhr_bpm"] == 49
    assert row["sleep_performance"] == 91
    assert row["day_strain"] == 12.6
