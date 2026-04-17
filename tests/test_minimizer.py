from __future__ import annotations

from datetime import date

from wellness.domain.models import (
    BodyWindow,
    GoalReportPayload,
    GoalSummary,
    NutritionWindow,
    RecoveryWindow,
    SleepWindow,
    TrainingWindow,
)
from wellness.egress.minimizer import minimize_for_egress


def test_minimize_for_egress_rounds_and_drops_pii_notes() -> None:
    report = GoalReportPayload(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 7),
        goals=[GoalSummary(metric="weight_kg", target=75.04, direction="lte", current=76.26)],
        sleep=SleepWindow(mean_min=427, mean_hrv=58.8, mean_rhr=51),
        recovery=RecoveryWindow(mean_recovery=73.6, mean_strain=12.74),
        body=BodyWindow(weight_kg_current=76.26, weight_kg_trend=-0.34, bf_pct_current=18.44),
        nutrition=NutritionWindow(mean_kcal=2198.9, mean_protein_g=161.6),
        training=TrainingWindow(n_sessions=4, mean_rpe=7.24, total_volume_kg=12456.4),
        notes=[
            "睡眠穩定，恢復不錯。",
            "Call me at +886 912 345 678",
            "email me at owner@example.com",
        ],
    )

    minimized = minimize_for_egress(report)

    assert minimized["goals"][0]["target"] == 75.0
    assert minimized["goals"][0]["current"] == 76.3
    assert minimized["sleep"]["mean_min"] == 425
    assert minimized["sleep"]["mean_hrv"] == 59
    assert minimized["nutrition"]["mean_protein_g"] == 162
    assert minimized["body"]["weight_kg_trend"] == -0.3
    assert minimized["training"]["total_volume_kg"] == 12456
    assert minimized["notes"] == ["睡眠穩定，恢復不錯。"]
