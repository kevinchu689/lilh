from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel

from wellness.domain.models import GoalReportPayload


EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[- ]?)?(?:\d{2,4}[- ]?){2,4}\d{2,4}\b")
TW_ID_RE = re.compile(r"\b[A-Z][12]\d{8}\b", re.IGNORECASE)


def minimize_for_egress(report: GoalReportPayload | BaseModel | dict[str, Any]) -> dict[str, Any]:
    data = report.model_dump() if isinstance(report, BaseModel) else dict(report)

    return {
        "period_start": str(data["period_start"]),
        "period_end": str(data["period_end"]),
        "goals": [
            {
                "metric": item["metric"],
                "target": _round_optional(item.get("target"), digits=1),
                "direction": item["direction"],
                "current": _round_optional(item.get("current"), digits=1),
            }
            for item in data.get("goals", [])
        ],
        "sleep": {
            "mean_min": _round_minutes(data["sleep"].get("mean_min")),
            "mean_hrv": _round_optional(data["sleep"].get("mean_hrv"), digits=0),
            "mean_rhr": _round_optional(data["sleep"].get("mean_rhr"), digits=0),
        },
        "recovery": {
            "mean_recovery": _round_optional(data["recovery"].get("mean_recovery"), digits=0),
            "mean_strain": _round_optional(data["recovery"].get("mean_strain"), digits=1),
        },
        "body": {
            "weight_kg_current": _round_optional(data["body"].get("weight_kg_current"), digits=1),
            "weight_kg_trend": _round_optional(data["body"].get("weight_kg_trend"), digits=1),
            "bf_pct_current": _round_optional(data["body"].get("bf_pct_current"), digits=1),
            "bf_pct_trend": _round_optional(data["body"].get("bf_pct_trend"), digits=1),
        },
        "nutrition": {
            "mean_kcal": _round_optional(data["nutrition"].get("mean_kcal"), digits=0),
            "mean_protein_g": _round_optional(data["nutrition"].get("mean_protein_g"), digits=0),
        },
        "training": {
            "n_sessions": int(data["training"].get("n_sessions") or 0),
            "mean_rpe": _round_optional(data["training"].get("mean_rpe"), digits=1),
            "total_volume_kg": _round_optional(data["training"].get("total_volume_kg"), digits=0),
        },
        "notes": [note for note in data.get("notes", []) if not contains_pii(note)],
    }


def contains_pii(value: str) -> bool:
    return bool(EMAIL_RE.search(value) or PHONE_RE.search(value) or TW_ID_RE.search(value))


def _round_optional(value: Any, *, digits: int) -> float | int | None:
    if value is None:
        return None
    rounded = round(float(value), digits)
    if digits == 0:
        return int(rounded)
    return rounded


def _round_minutes(value: Any) -> int | None:
    if value is None:
        return None
    minutes = int(round(float(value)))
    return int(5 * round(minutes / 5))
