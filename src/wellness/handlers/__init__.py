from __future__ import annotations

from wellness.handlers.analyze import handle_analyze_command
from wellness.handlers.body_photo import handle_body_photo_command
from wellness.handlers.check_in import (
    handle_check_in_command,
    handle_check_in_menu_callback,
    handle_check_in_menu_text,
)
from wellness.handlers.check_out import handle_check_out_command
from wellness.handlers.food import handle_food_command
from wellness.handlers.goal import handle_goal_command
from wellness.handlers.goal_menu import handle_goal_menu_callback, handle_goal_menu_command
from wellness.handlers.goals import handle_goals_command
from wellness.handlers.inbody import handle_inbody_command
from wellness.handlers.note import handle_note_command
from wellness.handlers.panic import handle_lock_command, handle_panic_command, handle_unlock_command
from wellness.handlers.profile import handle_profile_command
from wellness.handlers.schedule import handle_block_command, handle_schedule_command
from wellness.handlers.today import handle_today_command
from wellness.handlers.training_quality import handle_training_quality_command
from wellness.handlers.menu import handle_menu_callback, handle_menu_command
from wellness.handlers.whoop import handle_import_whoop_command, handle_whoop_document
from wellness.handlers.workout import handle_lift_command, handle_workout_help_command


def register_handlers(application: object) -> None:
    from telegram.ext import CallbackQueryHandler, CommandHandler, MessageHandler, filters

    application.add_handler(CommandHandler("food", handle_food_command), group=1)
    application.add_handler(CommandHandler("lift", handle_lift_command), group=1)
    application.add_handler(CommandHandler("workout", handle_workout_help_command), group=1)
    application.add_handler(CommandHandler("block", handle_block_command), group=1)
    application.add_handler(CommandHandler("schedule", handle_schedule_command), group=1)
    application.add_handler(CommandHandler("menu", handle_menu_command), group=1)
    application.add_handler(CommandHandler("profile", handle_profile_command), group=1)
    application.add_handler(CommandHandler("goal", handle_goal_command), group=1)
    application.add_handler(CommandHandler("goal_menu", handle_goal_menu_command), group=1)
    application.add_handler(CommandHandler("note", handle_note_command), group=1)
    application.add_handler(CommandHandler("check_in", handle_check_in_command), group=1)
    application.add_handler(CommandHandler("check_out", handle_check_out_command), group=1)
    application.add_handler(CommandHandler("training_quality", handle_training_quality_command), group=1)
    application.add_handler(CommandHandler("today", handle_today_command), group=1)
    application.add_handler(CommandHandler("goals", handle_goals_command), group=1)
    application.add_handler(CommandHandler("body", handle_body_photo_command), group=1)
    application.add_handler(CommandHandler("inbody", handle_inbody_command), group=1)
    application.add_handler(CommandHandler("import_whoop", handle_import_whoop_command), group=1)
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_check_in_menu_text),
        group=1,
    )
    application.add_handler(MessageHandler(filters.Document.ALL, handle_whoop_document), group=1)
    application.add_handler(
        CallbackQueryHandler(handle_check_in_menu_callback, pattern=r"^checkinmenu:"),
        group=1,
    )
    application.add_handler(CallbackQueryHandler(handle_menu_callback, pattern=r"^botmenu:"), group=1)
    application.add_handler(CallbackQueryHandler(handle_goal_menu_callback, pattern=r"^goalmenu:"), group=1)
    application.add_handler(CommandHandler("analyze", handle_analyze_command), group=1)
    application.add_handler(CommandHandler("lock", handle_lock_command), group=1)
    application.add_handler(CommandHandler("unlock", handle_unlock_command), group=1)
    application.add_handler(CommandHandler("panic", handle_panic_command), group=1)
