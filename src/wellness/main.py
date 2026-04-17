from __future__ import annotations

from contextlib import suppress

from loguru import logger

from wellness.db.connection import close_database, connect_database, initialize_database
from wellness.egress.gateway import EgressGateway
from wellness.handlers import register_handlers
from wellness.scheduler.jobs import register_jobs
from wellness.secrets_loader import load_settings


def build_application():
    from telegram.ext import ApplicationBuilder

    settings = load_settings()
    connection = connect_database(settings)
    initialize_database(connection)

    application = ApplicationBuilder().token(settings.telegram_bot_token).build()
    application.bot_data["settings"] = settings
    application.bot_data["db"] = connection
    application.bot_data["gateway"] = EgressGateway(settings)
    application.bot_data["locked"] = False
    application.bot_data["panic_mode"] = False

    register_handlers(application)
    register_jobs(application)
    return application


def run() -> None:
    application = build_application()
    settings = application.bot_data["settings"]
    logger.info("Starting wellness bot with owner chat id {}", settings.owner_chat_id)

    try:
        application.run_polling(allowed_updates=["message", "callback_query"])
    finally:
        with suppress(Exception):
            close_database(application.bot_data.get("db"))


if __name__ == "__main__":
    run()
