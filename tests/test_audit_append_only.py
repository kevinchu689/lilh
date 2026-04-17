from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from wellness.db.connection import initialize_database


def test_audit_log_rejects_update_and_delete() -> None:
    connection = sqlite3.connect(":memory:")
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "wellness"
        / "db"
        / "migrations"
        / "0001_initial.sql"
    )
    initialize_database(connection, migration_path)

    connection.execute(
        """
        INSERT INTO audit_log (ts, actor_chat_id, action, target, outcome, detail)
        VALUES (1, 1, 'test', 'audit', 'ok', 'seed')
        """
    )
    connection.commit()

    with pytest.raises(sqlite3.DatabaseError, match="append only"):
        connection.execute("UPDATE audit_log SET detail = 'changed' WHERE id = 1")

    with pytest.raises(sqlite3.DatabaseError, match="append only"):
        connection.execute("DELETE FROM audit_log WHERE id = 1")
