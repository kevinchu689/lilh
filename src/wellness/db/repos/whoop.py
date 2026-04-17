from __future__ import annotations

from typing import Any

from wellness.domain.models import WhoopDailyCreate


def upsert_whoop_daily(
    connection: Any,
    *,
    user_id: int,
    imported_at: int,
    record: WhoopDailyCreate,
) -> None:
    connection.execute(
        """
        INSERT INTO whoop_daily (
            user_id,
            date,
            recovery_score,
            hrv_ms,
            rhr_bpm,
            sleep_performance,
            sleep_total_min,
            day_strain,
            kilojoules,
            imported_at,
            source_hash
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, date) DO UPDATE SET
            recovery_score = COALESCE(excluded.recovery_score, whoop_daily.recovery_score),
            hrv_ms = COALESCE(excluded.hrv_ms, whoop_daily.hrv_ms),
            rhr_bpm = COALESCE(excluded.rhr_bpm, whoop_daily.rhr_bpm),
            sleep_performance = COALESCE(excluded.sleep_performance, whoop_daily.sleep_performance),
            sleep_total_min = COALESCE(excluded.sleep_total_min, whoop_daily.sleep_total_min),
            day_strain = COALESCE(excluded.day_strain, whoop_daily.day_strain),
            kilojoules = COALESCE(excluded.kilojoules, whoop_daily.kilojoules),
            imported_at = excluded.imported_at,
            source_hash = excluded.source_hash
        """,
        (
            user_id,
            record.date.isoformat(),
            record.recovery_score,
            record.hrv_ms,
            record.rhr_bpm,
            record.sleep_performance,
            record.sleep_total_min,
            record.day_strain,
            record.kilojoules,
            imported_at,
            record.source_hash,
        ),
    )
    connection.commit()
