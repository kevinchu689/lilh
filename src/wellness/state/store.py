from __future__ import annotations

import json
import uuid
from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


DEFAULT_PROFILE: dict[str, Any] = {
    "version": 1,
    "updated_at": None,
    "owner_chat_id": None,
    "display_name": None,
    "preferences": {
        "language": "zh-TW",
        "timezone": "Asia/Taipei",
    },
    "baseline": {
        "height_cm": None,
        "weight_kg": None,
        "body_fat_pct": None,
        "age": None,
        "sex": None,
        "training_days_per_week": None,
    },
    "notes": [],
}

DEFAULT_GOAL: dict[str, Any] = {
    "version": 1,
    "updated_at": None,
    "status": "draft",
    "goal_priority_model": {
        "order": ["aesthetic", "capability", "body_size"],
        "aesthetic": {
            "label": "體態",
            "priority": 1,
            "description": "先讓外型與線條變得更好看。",
            "key_metrics": ["body_fat_pct", "waist_cm", "mirror_score", "physique_photos"],
        },
        "capability": {
            "label": "表現",
            "priority": 2,
            "description": "維持 F45、詠春與日常輸出的功能性。",
            "key_metrics": ["whoop_recovery", "hrv_ms", "training_quality", "fatigue_level"],
        },
        "body_size": {
            "label": "體積",
            "priority": 3,
            "description": "只在不影響體態與表現時才追求變大。",
            "key_metrics": ["skeletal_muscle_kg", "weight_kg", "circumference_measurements"],
        },
    },
    "primary_objective": {
        "type": None,
        "cycle_name": None,
        "start_date": None,
        "end_date": None,
        "success_definition": None,
    },
    "secondary_objectives": [],
    "outcome_metrics": [],
    "process_targets": [],
    "training_structure": {
        "split": None,
        "priority": None,
        "training_types": [],
        "preferred_days": [],
        "session_labels": [],
        "preferred_time": None,
    },
    "reminder_plan": {
        "training_time": None,
        "protein_time": None,
        "sleep_winddown_time": None,
        "whoop_import_time": None,
    },
    "do_not_compromise_constraints": [],
    "decision_priority": [
        "safety",
        "recovery",
        "primary_objective",
        "consistency",
    ],
    "notes": [],
}


def ensure_state_layout(settings: Any) -> None:
    data_dir = Path(settings.data_dir)
    for directory in (
        data_dir / "profile",
        data_dir / "goals",
        data_dir / "notes",
        data_dir / "checkins",
        data_dir / "checkouts",
        data_dir / "training_quality",
        data_dir / "reminders",
        data_dir / "plans" / "daily",
        data_dir / "reviews" / "weekly",
        data_dir / "imports" / "whoop",
        data_dir / "logs",
    ):
        directory.mkdir(parents=True, exist_ok=True)


def load_profile(settings: Any) -> dict[str, Any]:
    return _load_json(profile_path(settings), DEFAULT_PROFILE)


def save_profile(settings: Any, payload: dict[str, Any]) -> None:
    ensure_state_layout(settings)
    _write_json(profile_path(settings), payload)


def load_goal(settings: Any) -> dict[str, Any]:
    return _load_json(goal_path(settings), DEFAULT_GOAL)


def save_goal(settings: Any, payload: dict[str, Any]) -> None:
    ensure_state_layout(settings)
    _write_json(goal_path(settings), payload)


def append_note(
    settings: Any,
    *,
    category: str,
    text: str,
    tags: list[str],
    valid_for_hours: int,
    source: str = "telegram",
) -> dict[str, Any]:
    ensure_state_layout(settings)
    now = local_now(settings)
    payload = {
        "is_template": False,
        "id": f"note-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "ts": now.isoformat(),
        "source": source,
        "category": category,
        "text": text,
        "valid_until": (now + timedelta(hours=valid_for_hours)).isoformat(),
        "tags": tags,
        "affects": ["today_plan"],
        "confidence": "self_report",
    }
    target = notes_month_path(settings, now)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def list_active_notes(settings: Any, *, limit: int = 5) -> list[dict[str, Any]]:
    ensure_state_layout(settings)
    now = local_now(settings)
    note_dir = Path(settings.data_dir) / "notes"
    notes: list[dict[str, Any]] = []

    for path in sorted(note_dir.glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            payload = json.loads(line)
            if payload.get("is_template"):
                continue
            valid_until = payload.get("valid_until")
            if valid_until is None:
                continue
            if datetime.fromisoformat(valid_until) < now:
                continue
            notes.append(payload)
            if len(notes) >= limit:
                return notes
    return notes


def append_checkout(
    settings: Any,
    *,
    target_date: date,
    training_status: str | None,
    nutrition_status: str | None,
    sleep_status: str | None,
    blocker: str | None,
    note: str | None,
    source: str = "telegram",
) -> dict[str, Any]:
    ensure_state_layout(settings)
    now = local_now(settings)
    payload = {
        "is_template": False,
        "id": f"checkout-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "date": target_date.isoformat(),
        "logged_at": now.isoformat(),
        "source": source,
        "training_status": training_status,
        "nutrition_status": nutrition_status,
        "sleep_status": sleep_status,
        "blocker": blocker,
        "note": note,
    }
    target = checkout_month_path(settings, target_date)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def append_checkin(
    settings: Any,
    *,
    target_date: date,
    weight_kg: float | None,
    sleep_hours: float | None,
    fatigue: int | None,
    stress: int | None,
    soreness_area: str | None,
    training_commitments: list[str],
    note: str | None,
    source: str = "telegram",
) -> dict[str, Any]:
    ensure_state_layout(settings)
    now = local_now(settings)
    payload = {
        "is_template": False,
        "id": f"checkin-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "date": target_date.isoformat(),
        "logged_at": now.isoformat(),
        "source": source,
        "weight_kg": weight_kg,
        "sleep_hours": sleep_hours,
        "fatigue": fatigue,
        "stress": stress,
        "soreness_area": soreness_area,
        "training_commitments": training_commitments,
        "note": note,
    }
    target = checkin_month_path(settings, target_date)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def latest_checkin_for_date(settings: Any, target_date: date) -> dict[str, Any] | None:
    ensure_state_layout(settings)
    for payload in _iter_checkin_entries(settings):
        if payload.get("date") == target_date.isoformat():
            return payload
    return None


def list_recent_checkins(settings: Any, *, limit: int = 5) -> list[dict[str, Any]]:
    ensure_state_layout(settings)
    results: list[dict[str, Any]] = []
    for payload in _iter_checkin_entries(settings):
        results.append(payload)
        if len(results) >= limit:
            return results
    return results


def latest_checkout_for_date(settings: Any, target_date: date) -> dict[str, Any] | None:
    ensure_state_layout(settings)
    for payload in _iter_checkout_entries(settings):
        if payload.get("date") == target_date.isoformat():
            return payload
    return None


def list_recent_checkouts(settings: Any, *, limit: int = 5) -> list[dict[str, Any]]:
    ensure_state_layout(settings)
    results: list[dict[str, Any]] = []
    for payload in _iter_checkout_entries(settings):
        results.append(payload)
        if len(results) >= limit:
            return results
    return results


def append_training_quality(
    settings: Any,
    *,
    target_date: date,
    session_type: str,
    quality_score: int,
    stimulus: str,
    fatigue_cost: str,
    focus: str | None,
    note: str | None,
    source: str = "telegram",
) -> dict[str, Any]:
    ensure_state_layout(settings)
    now = local_now(settings)
    payload = {
        "is_template": False,
        "id": f"training-quality-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "date": target_date.isoformat(),
        "logged_at": now.isoformat(),
        "source": source,
        "session_type": session_type,
        "quality_score": quality_score,
        "stimulus": stimulus,
        "fatigue_cost": fatigue_cost,
        "focus": focus,
        "note": note,
    }
    target = training_quality_month_path(settings, target_date)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def latest_training_quality_for_date(settings: Any, target_date: date) -> dict[str, Any] | None:
    ensure_state_layout(settings)
    for payload in _iter_training_quality_entries(settings):
        if payload.get("date") == target_date.isoformat():
            return payload
    return None


def list_recent_training_qualities(settings: Any, *, limit: int = 5) -> list[dict[str, Any]]:
    ensure_state_layout(settings)
    results: list[dict[str, Any]] = []
    for payload in _iter_training_quality_entries(settings):
        results.append(payload)
        if len(results) >= limit:
            return results
    return results


def append_sent_reminder(
    settings: Any,
    *,
    reminder_type: str,
    target_date: date,
    detail: str | None = None,
) -> dict[str, Any]:
    ensure_state_layout(settings)
    now = local_now(settings)
    payload = {
        "is_template": False,
        "id": f"reminder-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        "date": target_date.isoformat(),
        "sent_at": now.isoformat(),
        "reminder_type": reminder_type,
        "detail": detail,
    }
    target = reminders_month_path(settings, target_date)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def has_sent_reminder(settings: Any, *, reminder_type: str, target_date: date) -> bool:
    ensure_state_layout(settings)
    for payload in _iter_reminder_entries(settings):
        if payload.get("date") == target_date.isoformat() and payload.get("reminder_type") == reminder_type:
            return True
    return False


def upsert_metric(
    metrics: list[dict[str, Any]],
    *,
    metric: str,
    target_value: float,
    period: str,
    label: str | None = None,
) -> None:
    for item in metrics:
        if item.get("metric") == metric:
            item["target_value"] = target_value
            item["period"] = period
            if label:
                item["label"] = label
            return
    entry = {"metric": metric, "target_value": target_value, "period": period}
    if label:
        entry["label"] = label
    metrics.append(entry)


def profile_path(settings: Any) -> Path:
    return Path(settings.data_dir) / "profile" / "current.json"


def goal_path(settings: Any) -> Path:
    return Path(settings.data_dir) / "goals" / "current.json"


def daily_plan_path(settings: Any, current: datetime | None = None) -> Path:
    now = current or local_now(settings)
    return Path(settings.data_dir) / "plans" / "daily" / f"{now.strftime('%Y-%m-%d')}.md"


def notes_month_path(settings: Any, current: datetime | None = None) -> Path:
    now = current or local_now(settings)
    return Path(settings.data_dir) / "notes" / f"{now.strftime('%Y-%m')}.jsonl"


def checkout_month_path(settings: Any, current: date | datetime | None = None) -> Path:
    if current is None:
        token = local_now(settings)
    elif isinstance(current, datetime):
        token = current
    else:
        token = datetime.combine(current, datetime.min.time(), tzinfo=ZoneInfo(settings.timezone))
    return Path(settings.data_dir) / "checkouts" / f"{token.strftime('%Y-%m')}.jsonl"


def checkin_month_path(settings: Any, current: date | datetime | None = None) -> Path:
    if current is None:
        token = local_now(settings)
    elif isinstance(current, datetime):
        token = current
    else:
        token = datetime.combine(current, datetime.min.time(), tzinfo=ZoneInfo(settings.timezone))
    return Path(settings.data_dir) / "checkins" / f"{token.strftime('%Y-%m')}.jsonl"


def reminders_month_path(settings: Any, current: date | datetime | None = None) -> Path:
    if current is None:
        token = local_now(settings)
    elif isinstance(current, datetime):
        token = current
    else:
        token = datetime.combine(current, datetime.min.time(), tzinfo=ZoneInfo(settings.timezone))
    return Path(settings.data_dir) / "reminders" / f"{token.strftime('%Y-%m')}.jsonl"


def training_quality_month_path(settings: Any, current: date | datetime | None = None) -> Path:
    if current is None:
        token = local_now(settings)
    elif isinstance(current, datetime):
        token = current
    else:
        token = datetime.combine(current, datetime.min.time(), tzinfo=ZoneInfo(settings.timezone))
    return Path(settings.data_dir) / "training_quality" / f"{token.strftime('%Y-%m')}.jsonl"


def local_now(settings: Any) -> datetime:
    return datetime.now(tz=ZoneInfo(settings.timezone))


def clone_default_profile() -> dict[str, Any]:
    return deepcopy(DEFAULT_PROFILE)


def clone_default_goal() -> dict[str, Any]:
    return deepcopy(DEFAULT_GOAL)


def save_daily_plan(settings: Any, content: str, *, current: datetime | None = None) -> Path:
    ensure_state_layout(settings)
    path = daily_plan_path(settings, current)
    path.write_text(content, encoding="utf-8")
    return path


def _load_json(path: Path, default_payload: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return deepcopy(default_payload)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return _merge_defaults(payload, default_payload)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _iter_checkout_entries(settings: Any) -> list[dict[str, Any]]:
    checkout_dir = Path(settings.data_dir) / "checkouts"
    entries: list[dict[str, Any]] = []
    for path in sorted(checkout_dir.glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            payload = json.loads(line)
            if payload.get("is_template"):
                continue
            entries.append(payload)
    return entries


def _iter_checkin_entries(settings: Any) -> list[dict[str, Any]]:
    checkin_dir = Path(settings.data_dir) / "checkins"
    entries: list[dict[str, Any]] = []
    for path in sorted(checkin_dir.glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            payload = json.loads(line)
            if payload.get("is_template"):
                continue
            entries.append(payload)
    return entries


def _iter_reminder_entries(settings: Any) -> list[dict[str, Any]]:
    reminder_dir = Path(settings.data_dir) / "reminders"
    entries: list[dict[str, Any]] = []
    for path in sorted(reminder_dir.glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            payload = json.loads(line)
            if payload.get("is_template"):
                continue
            entries.append(payload)
    return entries


def _iter_training_quality_entries(settings: Any) -> list[dict[str, Any]]:
    target_dir = Path(settings.data_dir) / "training_quality"
    entries: list[dict[str, Any]] = []
    for path in sorted(target_dir.glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            payload = json.loads(line)
            if payload.get("is_template"):
                continue
            entries.append(payload)
    return entries


def _merge_defaults(payload: Any, default_payload: Any) -> Any:
    if isinstance(default_payload, dict) and isinstance(payload, dict):
        merged = deepcopy(default_payload)
        for key, value in payload.items():
            if key in merged:
                merged[key] = _merge_defaults(value, merged[key])
            else:
                merged[key] = value
        return merged
    return payload
