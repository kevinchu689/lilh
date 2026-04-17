from __future__ import annotations

import csv
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import re

from wellness.domain.models import WhoopDailyCreate


def parse_whoop_csv(csv_path: Path) -> list[WhoopDailyCreate]:
    try:
        import pandas as pd
    except ImportError:  # pragma: no cover - exercised only without pandas
        return _parse_with_csv_module(csv_path)

    frame = pd.read_csv(csv_path)
    records: list[WhoopDailyCreate] = []
    file_hash = sha256(csv_path.read_bytes()).hexdigest()

    for row in frame.to_dict(orient="records"):
        normalized = _normalize_row(row)
        records.append(
            WhoopDailyCreate.model_validate(
                _coerce_payload(normalized, raw_row=row, file_hash=file_hash)
            )
        )
    return records


def _parse_with_csv_module(csv_path: Path) -> list[WhoopDailyCreate]:
    file_hash = sha256(csv_path.read_bytes()).hexdigest()
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            WhoopDailyCreate.model_validate(
                _coerce_payload(normalized, raw_row=row, file_hash=file_hash)
            )
            for row in reader
            for normalized in [_normalize_row(row)]
        ]


def _maybe_int(value: str | None) -> int | None:
    return int(value) if value not in {None, ""} else None


def _maybe_float(value: str | None) -> float | None:
    return float(value) if value not in {None, ""} else None


def _normalize_row(row: dict[object, object]) -> dict[str, object]:
    normalized: dict[str, object] = {}
    for key, value in row.items():
        if key is None:
            continue
        canonical = _canonical_key(str(key))
        if canonical is None:
            continue
        normalized[canonical] = _normalize_value(value)
    return normalized


def _coerce_payload(
    normalized: dict[str, object],
    *,
    raw_row: dict[object, object],
    file_hash: str,
) -> dict[str, object]:
    date_value = normalized.get("date") or _derive_date(normalized, raw_row)
    if date_value is None:
        keys = ",".join(sorted(normalized))
        raise ValueError(f"unable to infer date from columns: {keys}")

    return {
        "date": date_value,
        "recovery_score": normalized.get("recovery_score"),
        "hrv_ms": normalized.get("hrv_ms"),
        "rhr_bpm": normalized.get("rhr_bpm"),
        "sleep_performance": normalized.get("sleep_performance"),
        "sleep_total_min": normalized.get("sleep_total_min") or _derive_sleep_total_min(normalized),
        "day_strain": normalized.get("day_strain"),
        "kilojoules": normalized.get("kilojoules"),
        "source_hash": file_hash,
    }


def _derive_date(normalized: dict[str, object], raw_row: dict[object, object]) -> str | None:
    for key in ("end", "start", "created_at", "updated_at"):
        raw = normalized.get(key)
        parsed = _coerce_date(raw)
        if parsed is not None:
            return parsed
    for value in raw_row.values():
        parsed = _coerce_date(value)
        if parsed is not None:
            return parsed
    return None


def _coerce_date(value: object) -> str | None:
    if value in {None, ""}:
        return None
    if isinstance(value, str):
        token = value.strip()
        if not token:
            return None
        if len(token) >= 10 and token[4] == "-" and token[7] == "-":
            return token[:10]
        try:
            return datetime.fromisoformat(token.replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            return None
    return None


def _derive_sleep_total_min(normalized: dict[str, object]) -> int | None:
    explicit_milli = _maybe_float(_stringify(normalized.get("sleep_total_milli")))
    if explicit_milli is not None:
        return int(round(explicit_milli / 60000))

    light = _maybe_float(_stringify(normalized.get("sleep_light_milli")))
    slow_wave = _maybe_float(_stringify(normalized.get("sleep_slow_wave_milli")))
    rem = _maybe_float(_stringify(normalized.get("sleep_rem_milli")))
    if any(value is not None for value in (light, slow_wave, rem)):
        total_sleep_milli = sum(value or 0 for value in (light, slow_wave, rem))
        return int(round(total_sleep_milli / 60000))

    in_bed = _maybe_float(_stringify(normalized.get("sleep_total_milli_in_bed")))
    awake = _maybe_float(_stringify(normalized.get("sleep_total_milli_awake"))) or 0.0
    no_data = _maybe_float(_stringify(normalized.get("sleep_total_milli_no_data"))) or 0.0
    if in_bed is None:
        return None
    return int(round(max(in_bed - awake - no_data, 0.0) / 60000))


def _normalize_value(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, float) and value != value:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _stringify(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)


def _canonical_key(raw_key: str) -> str | None:
    token = re.sub(r"[^a-z0-9]+", "_", raw_key.strip().lower()).strip("_")
    mapping = {
        "date": "date",
        "day": "date",
        "start": "start",
        "end": "end",
        "created_at": "created_at",
        "updated_at": "updated_at",
        "recovery": "recovery_score",
        "recovery_score": "recovery_score",
        "recovery_score_percent": "recovery_score",
        "score_recovery_score": "recovery_score",
        "hrv": "hrv_ms",
        "hrv_ms": "hrv_ms",
        "heart_rate_variability": "hrv_ms",
        "hrv_rmssd_milli": "hrv_ms",
        "score_hrv_rmssd_milli": "hrv_ms",
        "rhr": "rhr_bpm",
        "rhr_bpm": "rhr_bpm",
        "resting_heart_rate": "rhr_bpm",
        "resting_heart_rate_bpm": "rhr_bpm",
        "score_resting_heart_rate": "rhr_bpm",
        "sleep_performance": "sleep_performance",
        "sleep_performance_percentage": "sleep_performance",
        "score_sleep_performance_percentage": "sleep_performance",
        "sleep_total": "sleep_total_min",
        "sleep_total_min": "sleep_total_min",
        "total_sleep": "sleep_total_min",
        "total_sleep_min": "sleep_total_min",
        "sleep_milli": "sleep_total_milli",
        "total_sleep_time_milli": "sleep_total_milli",
        "score_stage_summary_total_in_bed_time_milli": "sleep_total_milli_in_bed",
        "score_stage_summary_total_awake_time_milli": "sleep_total_milli_awake",
        "score_stage_summary_total_no_data_time_milli": "sleep_total_milli_no_data",
        "score_stage_summary_total_light_sleep_time_milli": "sleep_light_milli",
        "score_stage_summary_total_slow_wave_sleep_time_milli": "sleep_slow_wave_milli",
        "score_stage_summary_total_rem_sleep_time_milli": "sleep_rem_milli",
        "day_strain": "day_strain",
        "daily_strain": "day_strain",
        "strain": "day_strain",
        "score_strain": "day_strain",
        "kilojoules": "kilojoules",
        "kj": "kilojoules",
        "kilojoule": "kilojoules",
        "score_kilojoule": "kilojoules",
        "score_kilojoules": "kilojoules",
    }
    return mapping.get(token)
