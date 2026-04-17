from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from wellness.domain.models import (
    BodyWindow,
    GoalReportPayload,
    GoalSummary,
    NutritionWindow,
    RecoveryWindow,
    SleepWindow,
    TrainingWindow,
)


def build_goal_report(
    connection: Any,
    *,
    user_id: int,
    timezone_name: str,
    period_days: int = 7,
    now: datetime | None = None,
) -> GoalReportPayload:
    zone = ZoneInfo(timezone_name)
    current = now.astimezone(zone) if now else datetime.now(tz=zone)
    period_end = current.date()
    period_start = period_end - timedelta(days=period_days - 1)

    start_dt = datetime.combine(period_start, time.min, tzinfo=zone)
    end_dt = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=zone)
    start_ts = int(start_dt.timestamp())
    end_ts = int(end_dt.timestamp())

    nutrition_row = connection.execute(
        """
        SELECT AVG(kcal) AS mean_kcal, AVG(protein_g) AS mean_protein_g
        FROM meals
        WHERE user_id = ? AND eaten_at >= ? AND eaten_at < ?
        """,
        (user_id, start_ts, end_ts),
    ).fetchone()

    training_row = connection.execute(
        """
        SELECT
          COUNT(DISTINCT workouts.id) AS n_sessions,
          AVG(workouts.rpe) AS mean_rpe,
          SUM(COALESCE(workout_sets.reps, 0) * COALESCE(workout_sets.weight_kg, 0)) AS total_volume_kg
        FROM workouts
        LEFT JOIN workout_sets ON workout_sets.workout_id = workouts.id
        WHERE workouts.user_id = ? AND workouts.started_at >= ? AND workouts.started_at < ?
        """,
        (user_id, start_ts, end_ts),
    ).fetchone()

    whoop_row = connection.execute(
        """
        SELECT
          AVG(sleep_total_min) AS mean_min,
          AVG(hrv_ms) AS mean_hrv,
          AVG(rhr_bpm) AS mean_rhr,
          AVG(recovery_score) AS mean_recovery,
          AVG(day_strain) AS mean_strain
        FROM whoop_daily
        WHERE user_id = ? AND date >= ? AND date <= ?
        """,
        (user_id, period_start.isoformat(), period_end.isoformat()),
    ).fetchone()

    inbody_rows = connection.execute(
        """
        SELECT measured_at, weight_kg, body_fat_pct
        FROM inbody_snapshots
        WHERE user_id = ? AND measured_at >= ? AND measured_at < ?
        ORDER BY measured_at ASC
        """,
        (user_id, start_ts, end_ts),
    ).fetchall()

    active_goals = connection.execute(
        """
        SELECT metric, target_value, direction
        FROM goals
        WHERE user_id = ? AND active = 1
        ORDER BY created_at ASC
        """,
        (user_id,),
    ).fetchall()

    body_window = _body_window(inbody_rows)
    current_values = {
        "weight_kg": body_window.weight_kg_current,
        "body_fat_pct": body_window.bf_pct_current,
        "sleep_avg_min": whoop_row["mean_min"] if whoop_row else None,
        "hrv_avg_ms": whoop_row["mean_hrv"] if whoop_row else None,
        "weekly_protein_avg_g": nutrition_row["mean_protein_g"] if nutrition_row else None,
    }

    goals = [
        GoalSummary(
            metric=row["metric"],
            target=row["target_value"],
            direction=row["direction"],
            current=current_values.get(row["metric"]),
        )
        for row in active_goals
    ]

    return GoalReportPayload(
        period_start=period_start,
        period_end=period_end,
        goals=goals,
        sleep=SleepWindow(
            mean_min=_as_int(whoop_row["mean_min"] if whoop_row else None),
            mean_hrv=whoop_row["mean_hrv"] if whoop_row else None,
            mean_rhr=_as_int(whoop_row["mean_rhr"] if whoop_row else None),
        ),
        recovery=RecoveryWindow(
            mean_recovery=whoop_row["mean_recovery"] if whoop_row else None,
            mean_strain=whoop_row["mean_strain"] if whoop_row else None,
        ),
        body=body_window,
        nutrition=NutritionWindow(
            mean_kcal=nutrition_row["mean_kcal"] if nutrition_row else None,
            mean_protein_g=nutrition_row["mean_protein_g"] if nutrition_row else None,
        ),
        training=TrainingWindow(
            n_sessions=int(training_row["n_sessions"] or 0) if training_row else 0,
            mean_rpe=training_row["mean_rpe"] if training_row else None,
            total_volume_kg=training_row["total_volume_kg"] if training_row else None,
        ),
        notes=[],
    )


def _body_window(rows: list[Any]) -> BodyWindow:
    if not rows:
        return BodyWindow()

    first = rows[0]
    last = rows[-1]
    first_weight = first["weight_kg"]
    last_weight = last["weight_kg"]
    first_bf = first["body_fat_pct"]
    last_bf = last["body_fat_pct"]

    return BodyWindow(
        weight_kg_current=last_weight,
        weight_kg_trend=_diff(last_weight, first_weight),
        bf_pct_current=last_bf,
        bf_pct_trend=_diff(last_bf, first_bf),
    )


def _diff(last: float | None, first: float | None) -> float | None:
    if last is None or first is None:
        return None
    return last - first


def _as_int(value: float | None) -> int | None:
    if value is None:
        return None
    return int(round(value))
