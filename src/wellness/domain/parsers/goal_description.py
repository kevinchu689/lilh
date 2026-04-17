from __future__ import annotations

from datetime import date, timedelta
import re


WEEKDAY_ALIASES = {
    "mon": "mon",
    "monday": "mon",
    "週一": "mon",
    "周一": "mon",
    "星期一": "mon",
    "禮拜一": "mon",
    "tue": "tue",
    "tues": "tue",
    "tuesday": "tue",
    "週二": "tue",
    "周二": "tue",
    "星期二": "tue",
    "禮拜二": "tue",
    "wed": "wed",
    "wednesday": "wed",
    "週三": "wed",
    "周三": "wed",
    "星期三": "wed",
    "禮拜三": "wed",
    "thu": "thu",
    "thur": "thu",
    "thurs": "thu",
    "thursday": "thu",
    "週四": "thu",
    "周四": "thu",
    "星期四": "thu",
    "禮拜四": "thu",
    "fri": "fri",
    "friday": "fri",
    "週五": "fri",
    "周五": "fri",
    "星期五": "fri",
    "禮拜五": "fri",
    "sat": "sat",
    "saturday": "sat",
    "週六": "sat",
    "周六": "sat",
    "星期六": "sat",
    "禮拜六": "sat",
    "sun": "sun",
    "sunday": "sun",
    "週日": "sun",
    "週天": "sun",
    "周日": "sun",
    "星期日": "sun",
    "星期天": "sun",
    "禮拜日": "sun",
    "禮拜天": "sun",
}


TIME_PATTERN = re.compile(
    r"(?:(?P<period>早上|上午|中午|下午|晚上|傍晚)\s*)?(?:(?P<hh>\d{1,2}):(?P<mm>\d{2})|(?P<hour>\d{1,2})點(?:(?P<minute>\d{1,2})分?)?(?P<half>半)?)"
)


def parse_goal_description(description: str, *, today: date) -> dict[str, str]:
    text = description.strip()
    lowered = text.lower()
    updates: dict[str, str] = {}

    goal_type = _goal_type(lowered)
    if goal_type is not None:
        updates["type"] = goal_type

    if weeks := _capture_int(text, r"(\d{1,2})\s*(?:週|周|weeks?|w\b)"):
        updates["start_date"] = today.isoformat()
        updates["end_date"] = (today + timedelta(days=weeks * 7 - 1)).isoformat()
        if goal_type is not None:
            updates["cycle_name"] = f"{goal_type}_{weeks}w"

    if value := _capture_float(
        text,
        [
            r"(?:體重|weight)[^\d]{0,8}(\d{2,3}(?:\.\d+)?)\s*(?:kg|公斤)",
            r"(?:到|降到|減到|目標)[^\d]{0,3}(\d{2,3}(?:\.\d+)?)\s*(?:kg|公斤)",
        ],
    ):
        updates["target_weight_kg"] = value

    if value := _capture_float(
        text,
        [
            r"(?:體脂|body fat)[^\d]{0,8}(\d{1,2}(?:\.\d+)?)\s*(?:%|％)",
            r"(?:到|降到|目標)[^\d]{0,3}(\d{1,2}(?:\.\d+)?)\s*(?:%|％)\s*(?:體脂)?",
        ],
    ):
        updates["target_body_fat_pct"] = value

    if value := _capture_float(text, [r"(?:蛋白質|protein)[^\d]{0,8}(\d{2,3}(?:\.\d+)?)\s*g"]):
        updates["protein_target_g"] = value

    sleep_minutes = _sleep_target_min(text)
    if sleep_minutes is not None:
        updates["sleep_target_min"] = str(sleep_minutes)

    if value := _capture_int(text, r"(?:每週|一週|weekly)[^\d]{0,8}(\d)\s*(?:天|次)"):
        updates["training_days_per_week"] = str(value)

    if split := _training_split(lowered):
        updates["training_split"] = split

    if priority := _training_priority(lowered):
        updates["training_priority"] = priority

    training_types = _training_types(lowered)
    if training_types:
        updates["training_types"] = ",".join(training_types)
        if "training_split" not in updates and "strength" not in training_types:
            updates["training_split"] = "mixed_modal"
    elif updates.get("training_split") in {"upper_lower", "push_pull_legs", "full_body"}:
        updates["training_types"] = "strength"

    preferred_days = _preferred_days(text)
    if preferred_days:
        updates["preferred_training_days"] = ",".join(preferred_days)

    if _variable_training_time(text):
        updates["preferred_training_time"] = "unscheduled"
    elif training_time := _context_time(text, ["訓練", "運動", "training", "workout", "健身"]):
        updates["preferred_training_time"] = training_time

    if _disable_training_reminder(text):
        updates["workout_reminder_time"] = "off"
    elif workout_reminder := _context_time_pair(text, ["訓練", "運動", "training", "workout", "健身"], ["提醒"]):
        updates["workout_reminder_time"] = workout_reminder

    if protein_time := _context_time_pair(text, ["蛋白", "protein", "高蛋白"], ["提醒"]):
        updates["protein_reminder_time"] = protein_time

    if sleep_time := _context_time_pair(text, ["睡前", "睡覺", "winddown", "上床"], ["提醒"]):
        updates["sleep_winddown_time"] = sleep_time

    if whoop_time := _context_time_pair(text, ["whoop"], ["提醒", "匯入", "上傳", "import"]):
        updates["whoop_import_time"] = whoop_time

    if priority_order := _goal_priority_order(text, lowered):
        updates["goal_priority_order"] = priority_order

    updates["success_definition"] = text[:200]
    return updates


def _goal_type(lowered: str) -> str | None:
    if any(token in lowered for token in ["減脂", "fat loss", "cut", "cutting"]):
        return "fat_loss"
    if any(token in lowered for token in ["增肌", "muscle gain", "bulk", "bulking"]):
        return "muscle_gain"
    if any(token in lowered for token in ["恢復", "recovery"]):
        return "recovery_first"
    if any(token in lowered for token in ["維持", "maintenance", "maintain"]):
        return "maintenance"
    return None


def _training_split(lowered: str) -> str | None:
    if any(token in lowered for token in ["mixed", "mixed_modal", "混合", "綜合"]):
        return "mixed_modal"
    if any(token in lowered for token in ["upper lower", "upper_lower", "上半身", "下半身", "上下身"]):
        return "upper_lower"
    if any(token in lowered for token in ["push pull legs", "push_pull_legs", "推拉腿"]):
        return "push_pull_legs"
    if any(token in lowered for token in ["full body", "full_body", "全身"]):
        return "full_body"
    return None


def _training_priority(lowered: str) -> str | None:
    if any(token in lowered for token in ["肌肥大", "hypertrophy"]):
        return "hypertrophy"
    if any(token in lowered for token in ["力量", "strength"]):
        return "strength"
    if any(token in lowered for token in ["表現", "performance"]):
        return "performance"
    if any(token in lowered for token in ["恢復", "recovery"]):
        return "recovery"
    return None


def _training_types(lowered: str) -> list[str]:
    detected: list[str] = []
    mapping = {
        "strength": ["重訓", "無氧", "肌力", "strength", "lifting", "weight training"],
        "cardio": ["有氧", "cardio", "aerobic", "run", "running", "zone 2"],
        "wing_chun": ["詠春", "wing chun", "wing_chun", "martial arts", "combat"],
        "sport_competition": ["比賽", "sport competition", "competition", "球類", "match", "game"],
        "mobility": ["mobility", "recovery", "伸展", "活動度"],
    }
    for code, tokens in mapping.items():
        if any(token in lowered for token in tokens):
            detected.append(code)
    return detected


def _variable_training_time(text: str) -> bool:
    patterns = [
        r"(?:訓練|運動|健身|training|workout)[^，,。；;]{0,10}(?:時間)?(?:不固定|不一定|浮動)",
        r"(?:時間)?(?:不固定|不一定|浮動)[^，,。；;]{0,10}(?:訓練|運動|健身|training|workout)",
        r"一週間每天不一定",
        r"每週每天不一定",
    ]
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _disable_training_reminder(text: str) -> bool:
    patterns = [
        r"(?:不(?:太)?需要|不用|不需|不要|不想)[^，,。；;]{0,8}(?:訓練|運動|健身|training|workout)?[^，,。；;]{0,6}提醒",
        r"(?:訓練|運動|健身|training|workout)[^，,。；;]{0,8}(?:不(?:太)?需要|不用|不需|不要|不想)[^，,。；;]{0,4}提醒",
    ]
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _goal_priority_order(text: str, lowered: str) -> str | None:
    has_aesthetic = any(token in lowered for token in ["體態", "好看", "aesthetic", "visual physique", "線條"])
    has_capability = any(token in lowered for token in ["表現", "好用", "capability", "performance", "功能"])
    has_size = any(token in lowered for token in ["體積", "變大", "body size", "muscle size", "bulk"])
    if "先變好看" in text or "先變好看" in lowered:
        return "aesthetic,capability,body_size"
    if has_aesthetic and has_capability and has_size:
        return "aesthetic,capability,body_size"
    return None


def _preferred_days(text: str) -> list[str]:
    normalized: list[str] = []
    for token, value in WEEKDAY_ALIASES.items():
        if token in text and value not in normalized:
            normalized.append(value)
    return normalized


def _context_time(text: str, keywords: list[str], *, window: int = 12) -> str | None:
    candidates: list[tuple[int, str]] = []
    for match in TIME_PATTERN.finditer(text):
        normalized = _normalize_time_match(match)
        if normalized is None:
            continue
        start, end = match.span()
        context = text[max(0, start - window) : min(len(text), end + window)].lower()
        if any(keyword.lower() in context for keyword in keywords):
            candidates.append((start, normalized))
    if candidates:
        return candidates[0][1]
    return None


def _context_time_pair(
    text: str,
    primary_keywords: list[str],
    secondary_keywords: list[str],
) -> str | None:
    clauses = [clause.strip() for clause in re.split(r"[，,。；;]", text) if clause.strip()]
    for clause in clauses:
        lowered = clause.lower()
        if not any(keyword.lower() in lowered for keyword in primary_keywords):
            continue
        if not any(keyword.lower() in lowered for keyword in secondary_keywords):
            continue
        for match in TIME_PATTERN.finditer(clause):
            normalized = _normalize_time_match(match)
            if normalized is not None:
                return normalized
    return None


def _normalize_time_match(match: re.Match[str]) -> str | None:
    if match.group("hh") is not None and match.group("mm") is not None:
        hour = int(match.group("hh"))
        minute = int(match.group("mm"))
    else:
        hour = int(match.group("hour") or 0)
        minute = int(match.group("minute") or 0)
        if match.group("half"):
            minute = 30
        period = match.group("period")
        if period in {"下午", "晚上", "傍晚"} and hour < 12:
            hour += 12
        if period == "中午" and hour < 11:
            hour += 12
        if period in {"早上", "上午"} and hour == 12:
            hour = 0

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def _sleep_target_min(text: str) -> int | None:
    hour_match = re.search(r"(?:睡眠|sleep)[^\d]{0,8}(\d{1,2}(?:\.\d+)?)\s*(?:小時|hr|hrs|hours?)", text, re.I)
    if hour_match is not None:
        return int(round(float(hour_match.group(1)) * 60))
    minute_match = re.search(r"(?:睡眠|sleep)[^\d]{0,8}(\d{2,4})\s*(?:分|分鐘|min)", text, re.I)
    if minute_match is not None:
        return int(minute_match.group(1))
    return None


def _capture_float(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match is not None:
            return match.group(1)
    return None


def _capture_int(text: str, pattern: str) -> int | None:
    match = re.search(pattern, text, re.I)
    if match is None:
        return None
    return int(match.group(1))


def _minus_minutes(value: str, minutes: int) -> str:
    hour, minute = [int(part) for part in value.split(":")]
    total = hour * 60 + minute - minutes
    total %= 24 * 60
    return f"{total // 60:02d}:{total % 60:02d}"
