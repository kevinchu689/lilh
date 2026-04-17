from __future__ import annotations

from datetime import date

from wellness.domain.parsers.goal_description import parse_goal_description


def test_parse_goal_description_extracts_actionable_fields() -> None:
    updates = parse_goal_description(
        "我想在8週內減脂到75kg，體脂15%，每週練4天，上下身 split，週一週三週五週六訓練，蛋白質160g，睡眠7.5小時，18:30訓練，18:00提醒我訓練，23:00提醒我睡覺。",
        today=date(2026, 4, 17),
    )

    assert updates["type"] == "fat_loss"
    assert updates["start_date"] == "2026-04-17"
    assert updates["end_date"] == "2026-06-11"
    assert updates["target_weight_kg"] == "75"
    assert updates["target_body_fat_pct"] == "15"
    assert updates["training_days_per_week"] == "4"
    assert updates["training_split"] == "upper_lower"
    assert updates["training_types"] == "strength"
    assert updates["preferred_training_days"] == "mon,wed,fri,sat"
    assert updates["protein_target_g"] == "160"
    assert updates["sleep_target_min"] == "450"
    assert updates["preferred_training_time"] == "18:30"
    assert updates["workout_reminder_time"] == "18:00"
    assert updates["sleep_winddown_time"] == "23:00"


def test_parse_goal_description_keeps_training_time_without_auto_reminder() -> None:
    updates = parse_goal_description(
        "接下來6週想增肌，每週練3天，推拉腿，週二週四週六訓練，晚上7點 training，蛋白質180g。",
        today=date(2026, 4, 17),
    )

    assert updates["type"] == "muscle_gain"
    assert updates["training_split"] == "push_pull_legs"
    assert updates["training_types"] == "strength"
    assert updates["preferred_training_days"] == "tue,thu,sat"
    assert updates["preferred_training_time"] == "19:00"
    assert "workout_reminder_time" not in updates


def test_parse_goal_description_extracts_mixed_training_types() -> None:
    updates = parse_goal_description(
        "我每週想練4天，包含有氧、詠春拳訓練和運動比賽，晚上7點訓練。",
        today=date(2026, 4, 17),
    )

    assert updates["training_types"] == "cardio,wing_chun,sport_competition"
    assert updates["training_split"] == "mixed_modal"


def test_parse_goal_description_supports_variable_training_time_and_no_training_reminder() -> None:
    updates = parse_goal_description(
        "我想每週練4天，包含有氧和詠春，訓練時間一週間每天不一定，也不太需要運動提醒。",
        today=date(2026, 4, 17),
    )

    assert updates["training_types"] == "cardio,wing_chun"
    assert updates["training_split"] == "mixed_modal"
    assert updates["preferred_training_time"] == "unscheduled"
    assert updates["workout_reminder_time"] == "off"


def test_parse_goal_description_extracts_goal_priority_order() -> None:
    updates = parse_goal_description(
        "我的策略是先變好看，再維持好用，最後才考慮變大。",
        today=date(2026, 4, 17),
    )

    assert updates["goal_priority_order"] == "aesthetic,capability,body_size"
