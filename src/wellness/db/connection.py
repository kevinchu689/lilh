from __future__ import annotations

from pathlib import Path
from typing import Any

from loguru import logger

from wellness.config import Settings

try:
    import sqlcipher3.dbapi2 as sqlite

    SQLCIPHER_ENABLED = True
except ImportError:  # pragma: no cover - depends on local environment
    import sqlite3 as sqlite  # type: ignore[no-redef]

    SQLCIPHER_ENABLED = False


def connect_database(settings: Settings) -> Any:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
    settings.photo_dir.mkdir(parents=True, exist_ok=True)

    connection = sqlite.connect(str(settings.db_path))
    connection.row_factory = sqlite.Row

    if SQLCIPHER_ENABLED:
        connection.execute(f"PRAGMA key = \"x'{settings.sqlcipher_key}'\"")
        connection.execute("PRAGMA cipher_page_size = 4096")
        connection.execute("PRAGMA kdf_iter = 256000")
        logger.info("Connected to SQLCipher database at {}", settings.db_path)
    else:
        logger.warning("sqlcipher3-binary not available, falling back to sqlite3 for local development")

    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(connection: Any, migration_path: Path | None = None) -> None:
    sql_path = migration_path or Path(__file__).resolve().parent / "migrations" / "0001_initial.sql"
    connection.executescript(sql_path.read_text(encoding="utf-8"))
    connection.commit()


def close_database(connection: Any | None) -> None:
    if connection is not None:
        connection.close()
