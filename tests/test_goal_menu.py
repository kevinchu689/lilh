from __future__ import annotations

from datetime import date

from wellness.handlers.goal_menu import (
    _default_session_labels,
    _recommended_days,
    draft_to_goal_updates,
)


def test_goal_menu_draft_to_goal_updates_builds_executable_goal() -> None:
    updates = draft_to_goal_updates(
        {
            "objective": "fat_loss",
            "cycle_weeks": "8",
            "training_days_per_week": "4",
            "training_types": "strength,cardio",
            "training_split": "upper_lower",
            "protein_target_g": "160",
            "sleep_target_min": "450",
            "preferred_training_time": "18:30",
            "workout_reminder_time": "auto_minus_30",
            "sleep_winddown_time": "23:00",
        },
        today=date(2026, 4, 17),
    )

    assert updates["type"] == "fat_loss"
    assert updates["cycle_name"] == "fat_loss_8w"
    assert updates["start_date"] == "2026-04-17"
    assert updates["end_date"] == "2026-06-11"
    assert updates["training_types"] == "strength,cardio"
    assert updates["preferred_training_days"] == "mon,wed,fri,sat"
    assert updates["session_labels"] == "upper_a,lower_a,upper_b,lower_b"
    assert updates["workout_reminder_time"] == "18:00"


def test_goal_menu_draft_to_goal_updates_allows_variable_training_time_and_no_reminder() -> None:
    updates = draft_to_goal_updates(
        {
            "objective": "fat_loss",
            "cycle_weeks": "8",
            "training_days_per_week": "4",
            "training_types": "cardio,wing_chun",
            "training_split": "mixed_modal",
            "protein_target_g": "160",
            "sleep_target_min": "450",
            "preferred_training_time": "unscheduled",
            "workout_reminder_time": "off",
            "sleep_winddown_time": "23:00",
        },
        today=date(2026, 4, 17),
    )

    assert updates["preferred_training_time"] == "unscheduled"
    assert updates["workout_reminder_time"] == "off"
    assert updates["session_labels"] == "cardio_1,wing_chun_1,cardio_2,wing_chun_2"


def test_goal_menu_recommended_days_and_default_sessions() -> None:
    assert _recommended_days(3) == ["mon", "wed", "fri"]
    assert _default_session_labels("push_pull_legs", 3, ["strength"]) == ["push", "pull", "legs"]
    assert _default_session_labels("mixed_modal", 4, ["cardio", "wing_chun"]) == [
        "cardio_1",
        "wing_chun_1",
        "cardio_2",
        "wing_chun_2",
    ]
