from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from wellness.state.store import (
    latest_checkin_for_date,
    latest_checkout_for_date,
    latest_training_quality_for_date,
    list_active_notes,
    load_goal,
    load_profile,
    local_now,
)


@dataclass
class TodayPlan:
    generated_at: datetime
    confidence: str
    confidence_reason: str
    goal_priority_summary: str
    traffic_light: str
    traffic_light_reason: str
    whoop_freshness_level: str
    whoop_freshness_label: str
    whoop_completeness_label: str
    planned_training_day: bool
    planned_session_label: str | None
    reminder_preview: list[str]
    training_target_days: int | None
    training_target_source: str
    workouts_completed_this_week: int
    latest_whoop_date: str | None
    whoop_freshness_days: int | None
    recovery_level: str
    status_summary: str
    training_recommendation: str
    training_reason: str
    nutrition_focus: str
    recovery_focus: str
    sleep_target_min: int | None
    protein_target_g: int | None
    top_tasks: list[str]
    active_notes: list[dict[str, Any]]
    today_checkin_summary: str
    yesterday_checkout_summary: str
    yesterday_training_quality_summary: str
    checkin_remediation: str | None
    checkout_remediation: str | None


def build_today_plan(connection: Any, settings: Any, *, user_id: int) -> TodayPlan:
    now = local_now(settings)
    zone = ZoneInfo(settings.timezone)
    today = now.date()

    profile = load_profile(settings)
    goal = load_goal(settings)
    goal_priority_order = _goal_priority_order(goal)
    goal_priority_summary = _goal_priority_summary(goal_priority_order)
    notes = list_active_notes(settings, limit=5)
    today_checkin = latest_checkin_for_date(settings, today)
    yesterday_checkout = latest_checkout_for_date(settings, today - timedelta(days=1))
    yesterday_training_quality = latest_training_quality_for_date(settings, today - timedelta(days=1))
    latest_whoop = _latest_whoop_row(connection, user_id)
    workouts_completed = _workouts_this_week(connection, user_id, zone, now)

    goal_training_days = _goal_process_target(goal, "training_sessions_per_week")
    profile_training_days = profile["baseline"].get("training_days_per_week")
    training_structure = goal.get("training_structure", {})
    weekday_code = now.strftime("%a").lower()[:3]
    planned_training_day = weekday_code in training_structure.get("preferred_days", [])
    planned_session_label = _planned_session_label(training_structure, weekday_code)
    if goal_training_days is not None:
        training_target_days = int(goal_training_days)
        training_target_source = "goal"
    elif profile_training_days is not None:
        training_target_days = int(profile_training_days)
        training_target_source = "profile baseline"
    else:
        training_target_days = None
        training_target_source = "unset"

    protein_target_g = _goal_process_target(goal, "protein_g")
    sleep_target_min = _goal_process_target(goal, "sleep_min")

    whoop_date = None
    whoop_freshness_days = None
    recovery_score = None
    sleep_total_min = None
    sleep_performance = None
    if latest_whoop is not None:
        whoop_date = latest_whoop["date"]
        whoop_freshness_days = (today - datetime.fromisoformat(whoop_date).date()).days
        recovery_score = latest_whoop["recovery_score"]
        sleep_total_min = latest_whoop["sleep_total_min"]
        sleep_performance = latest_whoop["sleep_performance"]

    whoop_freshness_level, whoop_freshness_label = _whoop_freshness(whoop_freshness_days)
    whoop_has_sleep_data = sleep_total_min is not None or sleep_performance is not None
    whoop_completeness_label = _whoop_completeness_label(
        has_whoop=latest_whoop is not None,
        has_sleep_data=whoop_has_sleep_data,
    )
    confidence, confidence_reason = _confidence(
        goal=goal,
        profile=profile,
        notes=notes,
        today_checkin=today_checkin,
        whoop_freshness_days=whoop_freshness_days,
        whoop_has_sleep_data=whoop_has_sleep_data,
    )

    injury_flag = _has_keywords(notes, ["膝", "痛", "injury", "pain", "受傷"])
    fatigue_flag = _has_keywords(notes, ["睡", "累", "fatigue", "tired", "疲勞"])
    social_flag = _has_keywords(notes, ["聚餐", "應酬", "dinner", "聚會"])
    today_training_commitments = _checkin_training_commitments(today_checkin)
    yesterday_training_status = _checkout_field(yesterday_checkout, "training_status")
    yesterday_nutrition_status = _checkout_field(yesterday_checkout, "nutrition_status")
    yesterday_sleep_status = _checkout_field(yesterday_checkout, "sleep_status")
    yesterday_blocker = _checkout_field(yesterday_checkout, "blocker")
    yesterday_training_quality_signal = _training_quality_signal(yesterday_training_quality)
    recovery_level = _recovery_level(recovery_score, whoop_freshness_days)

    traffic_light, traffic_light_reason = _traffic_light(
        recovery_level=recovery_level,
        injury_flag=injury_flag,
        fatigue_flag=fatigue_flag,
        today_checkin=today_checkin,
        yesterday_sleep_status=yesterday_sleep_status,
        yesterday_blocker=yesterday_blocker,
        sleep_total_min=sleep_total_min,
        sleep_target_min=sleep_target_min,
        whoop_freshness_days=whoop_freshness_days,
    )

    training_recommendation, training_reason, status_summary = _training_decision(
        goal_priority_order=goal_priority_order,
        traffic_light=traffic_light,
        traffic_light_reason=traffic_light_reason,
        recovery_level=recovery_level,
        injury_flag=injury_flag,
        fatigue_flag=fatigue_flag,
        planned_training_day=planned_training_day,
        planned_session_label=planned_session_label,
        today_training_commitments=today_training_commitments,
        yesterday_training_status=yesterday_training_status,
        yesterday_sleep_status=yesterday_sleep_status,
        yesterday_blocker=yesterday_blocker,
        yesterday_training_quality=yesterday_training_quality,
        yesterday_training_quality_signal=yesterday_training_quality_signal,
        training_target_days=training_target_days,
        workouts_completed=workouts_completed,
        sleep_total_min=sleep_total_min,
        sleep_target_min=sleep_target_min,
        whoop_freshness_days=whoop_freshness_days,
    )

    nutrition_focus = _nutrition_focus(
        goal_priority_order=goal_priority_order,
        goal_type=goal["primary_objective"].get("type"),
        protein_target_g=protein_target_g,
        social_flag=social_flag,
        yesterday_nutrition_status=yesterday_nutrition_status,
        yesterday_blocker=yesterday_blocker,
    )
    recovery_focus = _recovery_focus(
        goal_priority_order=goal_priority_order,
        sleep_target_min=sleep_target_min,
        fatigue_flag=fatigue_flag,
        yesterday_sleep_status=yesterday_sleep_status,
        yesterday_blocker=yesterday_blocker,
        whoop_freshness_days=whoop_freshness_days,
        whoop_has_sleep_data=whoop_has_sleep_data,
    )
    reminder_preview = _reminder_preview(goal)

    top_tasks = _top_tasks(
        goal_priority_order=goal_priority_order,
        traffic_light=traffic_light,
        training_recommendation=training_recommendation,
        nutrition_focus=nutrition_focus,
        recovery_focus=recovery_focus,
        planned_training_day=planned_training_day,
        planned_session_label=planned_session_label,
        today_training_commitments=today_training_commitments,
        protein_target_g=protein_target_g,
        sleep_target_min=sleep_target_min,
        yesterday_training_status=yesterday_training_status,
        yesterday_blocker=yesterday_blocker,
        yesterday_training_quality_signal=yesterday_training_quality_signal,
        training_target_days=training_target_days,
        workouts_completed=workouts_completed,
    )
    today_checkin_summary, checkin_remediation = _checkin_status(today_checkin=today_checkin)
    yesterday_checkout_summary, checkout_remediation = _checkout_status(
        yesterday_checkout=yesterday_checkout,
    )
    yesterday_training_quality_summary = _training_quality_status(
        yesterday_training_quality=yesterday_training_quality,
    )

    return TodayPlan(
        generated_at=now,
        confidence=confidence,
        confidence_reason=confidence_reason,
        goal_priority_summary=goal_priority_summary,
        traffic_light=traffic_light,
        traffic_light_reason=traffic_light_reason,
        whoop_freshness_level=whoop_freshness_level,
        whoop_freshness_label=whoop_freshness_label,
        whoop_completeness_label=whoop_completeness_label,
        planned_training_day=planned_training_day,
        planned_session_label=planned_session_label,
        reminder_preview=reminder_preview,
        training_target_days=training_target_days,
        training_target_source=training_target_source,
        workouts_completed_this_week=workouts_completed,
        latest_whoop_date=whoop_date,
        whoop_freshness_days=whoop_freshness_days,
        recovery_level=recovery_level,
        status_summary=status_summary,
        training_recommendation=training_recommendation,
        training_reason=training_reason,
        nutrition_focus=nutrition_focus,
        recovery_focus=recovery_focus,
        sleep_target_min=int(sleep_target_min) if sleep_target_min is not None else None,
        protein_target_g=int(protein_target_g) if protein_target_g is not None else None,
        top_tasks=top_tasks,
        active_notes=notes,
        today_checkin_summary=today_checkin_summary,
        yesterday_checkout_summary=yesterday_checkout_summary,
        yesterday_training_quality_summary=yesterday_training_quality_summary,
        checkin_remediation=checkin_remediation,
        checkout_remediation=checkout_remediation,
    )


def render_today_plan(plan: TodayPlan) -> str:
    note_text = "；".join(note["text"] for note in plan.active_notes) if plan.active_notes else "無"
    whoop_text = (
        f"{plan.latest_whoop_date}（距今 {plan.whoop_freshness_days} 天）"
        if plan.latest_whoop_date is not None and plan.whoop_freshness_days is not None
        else "無可用 Whoop"
    )
    training_target_text = (
        f"{plan.training_target_days}天（來源：{plan.training_target_source}）"
        if plan.training_target_days is not None
        else "未設定"
    )
    session_text = (
        f"{plan.planned_session_label}（今天是計畫訓練日）"
        if plan.planned_training_day and plan.planned_session_label
        else "今天是計畫訓練日"
        if plan.planned_training_day
        else "今天不是主要訓練日"
    )
    return "\n".join(
        [
            "Today Plan",
            f"資料可信度：{plan.confidence}",
            f"判斷依據：{plan.confidence_reason}",
            f"目標優先序：{plan.goal_priority_summary}",
            f"決策燈號：{plan.traffic_light}",
            f"燈號理由：{plan.traffic_light_reason}",
            f"Whoop 新鮮度：{plan.whoop_freshness_level} {plan.whoop_freshness_label}",
            f"Whoop 完整度：{plan.whoop_completeness_label}",
            f"最新 Whoop：{whoop_text}",
            f"今日 check-in：{plan.today_checkin_summary}",
            f"昨晚 check-out：{plan.yesterday_checkout_summary}",
            f"昨天訓練品質：{plan.yesterday_training_quality_summary}",
            f"今日訓練排程：{session_text}",
            f"本週訓練目標：{training_target_text}",
            f"本週已完成訓練：{plan.workouts_completed_this_week} 次",
            f"今日狀態：{plan.status_summary}",
            f"恢復等級：{plan.recovery_level}",
            "",
            "今日訓練建議",
            f"- {plan.training_recommendation}",
            f"- 原因：{plan.training_reason}",
            "",
            "今日飲食重點",
            f"- {plan.nutrition_focus}",
            "",
            "今日恢復重點",
            f"- {plan.recovery_focus}",
            "",
            "今日必做 3 件事",
            f"1. {plan.top_tasks[0]}",
            f"2. {plan.top_tasks[1]}",
            f"3. {plan.top_tasks[2]}",
            "",
            f"有效中的 notes：{note_text}",
            f"今日提醒節點：{' / '.join(plan.reminder_preview) if plan.reminder_preview else '未設定'}",
            *([f"check-in 補救：{plan.checkin_remediation}"] if plan.checkin_remediation else []),
            *([f"補救任務：{plan.checkout_remediation}"] if plan.checkout_remediation else []),
        ]
    )


def render_today_plan_markdown(plan: TodayPlan) -> str:
    return "\n".join(
        [
            "# Today Plan",
            "",
            f"Generated At: {plan.generated_at.isoformat()}",
            f"Data Confidence: {plan.confidence}",
            f"Confidence Reason: {plan.confidence_reason}",
            f"Goal Priority: {plan.goal_priority_summary}",
            f"Traffic Light: {plan.traffic_light}",
            f"Traffic Light Reason: {plan.traffic_light_reason}",
            f"Whoop Freshness Level: {plan.whoop_freshness_level}",
            f"Whoop Freshness Label: {plan.whoop_freshness_label}",
            f"Whoop Completeness: {plan.whoop_completeness_label}",
            f"Latest Whoop Date: {plan.latest_whoop_date or '-'}",
            f"Whoop Freshness Days: {plan.whoop_freshness_days if plan.whoop_freshness_days is not None else '-'}",
            f"Today Check-in: {plan.today_checkin_summary}",
            f"Yesterday Checkout: {plan.yesterday_checkout_summary}",
            f"Yesterday Training Quality: {plan.yesterday_training_quality_summary}",
            f"Planned Training Day: {plan.planned_training_day}",
            f"Planned Session: {plan.planned_session_label or '-'}",
            f"Weekly Training Target: {plan.training_target_days if plan.training_target_days is not None else '-'}",
            f"Training Target Source: {plan.training_target_source}",
            f"Completed Workouts This Week: {plan.workouts_completed_this_week}",
            "",
            "## Summary",
            "",
            f"- Status: {plan.status_summary}",
            f"- Recovery Level: {plan.recovery_level}",
            "",
            "## Training",
            "",
            f"- Recommendation: {plan.training_recommendation}",
            f"- Reason: {plan.training_reason}",
            "",
            "## Nutrition",
            "",
            f"- Focus: {plan.nutrition_focus}",
            f"- Protein Target: {plan.protein_target_g if plan.protein_target_g is not None else '-'}",
            "",
            "## Recovery",
            "",
            f"- Focus: {plan.recovery_focus}",
            f"- Sleep Target Min: {plan.sleep_target_min if plan.sleep_target_min is not None else '-'}",
            "",
            "## Top Tasks",
            "",
            f"1. {plan.top_tasks[0]}",
            f"2. {plan.top_tasks[1]}",
            f"3. {plan.top_tasks[2]}",
            "",
            "## Active Notes",
            "",
            *[f"- [{note['category']}] {note['text']} (until {note['valid_until']})" for note in plan.active_notes],
            "",
            "## Reminder Preview",
            "",
            *[f"- {item}" for item in plan.reminder_preview],
            *(
                [
                    "",
                    "## Remediation",
                    "",
                    *([f"- {plan.checkin_remediation}"] if plan.checkin_remediation else []),
                    *([f"- {plan.checkout_remediation}"] if plan.checkout_remediation else []),
                ]
                if plan.checkout_remediation or plan.checkin_remediation
                else []
            ),
        ]
    )


def _confidence(
    *,
    goal: dict[str, Any],
    profile: dict[str, Any],
    notes: list[dict[str, Any]],
    today_checkin: dict[str, Any] | None,
    whoop_freshness_days: int | None,
    whoop_has_sleep_data: bool,
) -> tuple[str, str]:
    profile_ready = profile["baseline"].get("height_cm") is not None and profile["baseline"].get("weight_kg") is not None
    goal_ready = goal.get("status") == "active" and goal["primary_objective"].get("type") is not None
    checkin_ready = today_checkin is not None

    if profile_ready and goal_ready and whoop_freshness_days is not None and whoop_freshness_days <= 1 and whoop_has_sleep_data:
        return "高", "profile、goal 與近 1 天內的 Whoop 資料齊全"
    if profile_ready and goal_ready and checkin_ready and whoop_freshness_days is not None and whoop_freshness_days <= 1:
        return "高", "已結合今日 check-in 與近 1 天內的 Whoop 資料"
    if profile_ready and goal_ready and whoop_freshness_days is not None and whoop_freshness_days <= 1:
        return "中", "Whoop 已更新，但缺少睡眠欄位，今天仍以略保守的版本判讀"
    if profile_ready and goal_ready and checkin_ready:
        return "中", "profile、goal 與今日 check-in 齊全，已可做當日調整"
    if profile_ready and goal_ready and ((whoop_freshness_days is not None and whoop_freshness_days <= 3) or notes):
        return "中", "核心設定完整，但 Whoop 不是最新，已結合有效中的 notes"
    return "低", "Whoop 缺失或設定尚未完整，今天採保守建議"


def _whoop_freshness(whoop_freshness_days: int | None) -> tuple[str, str]:
    if whoop_freshness_days is None:
        return "D", "無 Whoop 資料"
    if whoop_freshness_days <= 1:
        return "A", "新鮮"
    if whoop_freshness_days <= 3:
        return "B", "可用但不是最新"
    return "C", "過期"


def _whoop_completeness_label(*, has_whoop: bool, has_sleep_data: bool) -> str:
    if not has_whoop:
        return "無 Whoop 資料"
    if has_sleep_data:
        return "含 physiological_cycles + sleep 欄位"
    return "只有 physiological_cycles，缺 sleep 欄位"


def _goal_process_target(goal: dict[str, Any], metric: str) -> float | None:
    for item in goal.get("process_targets", []):
        if item.get("metric") == metric:
            return float(item["target_value"])
    return None


def _goal_priority_order(goal: dict[str, Any]) -> list[str]:
    payload = goal.get("goal_priority_model", {})
    order = payload.get("order")
    if isinstance(order, list) and order:
        return [item for item in order if isinstance(item, str)]
    return ["aesthetic", "capability", "body_size"]


def _goal_priority_summary(order: list[str]) -> str:
    labels = {
        "aesthetic": "體態",
        "capability": "表現",
        "body_size": "體積",
    }
    return " > ".join(labels.get(item, item) for item in order)


def _aesthetic_first(order: list[str]) -> bool:
    return bool(order) and order[0] == "aesthetic"


def _latest_whoop_row(connection: Any, user_id: int) -> Any | None:
    return connection.execute(
        """
        SELECT date, recovery_score, sleep_total_min, sleep_performance
        FROM whoop_daily
        WHERE user_id = ?
        ORDER BY date DESC
        LIMIT 1
        """,
        (user_id,),
    ).fetchone()


def _workouts_this_week(connection: Any, user_id: int, zone: ZoneInfo, now: datetime) -> int:
    week_start = now.date() - timedelta(days=now.weekday())
    start_dt = datetime.combine(week_start, time.min, tzinfo=zone)
    end_dt = start_dt + timedelta(days=7)
    row = connection.execute(
        """
        SELECT COUNT(*) AS count
        FROM workouts
        WHERE user_id = ? AND started_at >= ? AND started_at < ?
        """,
        (user_id, int(start_dt.timestamp()), int(end_dt.timestamp())),
    ).fetchone()
    return int(row["count"] or 0)


def _recovery_level(recovery_score: int | None, whoop_freshness_days: int | None) -> str:
    if recovery_score is None or whoop_freshness_days is None or whoop_freshness_days > 3:
        return "未知"
    if recovery_score >= 67:
        return "高"
    if recovery_score >= 34:
        return "中"
    return "低"


def _training_decision(
    *,
    goal_priority_order: list[str],
    traffic_light: str,
    traffic_light_reason: str,
    recovery_level: str,
    injury_flag: bool,
    fatigue_flag: bool,
    planned_training_day: bool,
    planned_session_label: str | None,
    today_training_commitments: list[str],
    yesterday_training_status: str | None,
    yesterday_sleep_status: str | None,
    yesterday_blocker: str | None,
    yesterday_training_quality: dict[str, Any] | None,
    yesterday_training_quality_signal: str | None,
    training_target_days: int | None,
    workouts_completed: int,
    sleep_total_min: int | None,
    sleep_target_min: float | None,
    whoop_freshness_days: int | None,
) -> tuple[str, str, str]:
    status_summary = _status_summary_from_light(traffic_light)
    commitment_text = _commitment_prefix(today_training_commitments)
    if _aesthetic_first(goal_priority_order) and _capability_output_day(today_training_commitments) and not planned_training_day:
        return (
            commitment_text + "今天已有能力型輸出安排，不再額外堆訓練量，先把體態與恢復放前面。",
            "目前優先序是體態 > 表現 > 體積；今天的主要輸出不是增肌型主訓，額外加量對體態的邊際收益低。",
            status_summary,
        )
    if injury_flag or yesterday_blocker == "pain":
        return (
            commitment_text + "今天以主動恢復或避開不適部位為主。",
            "有效中的 note 或昨晚 check-out 顯示有疼痛或受傷訊號。",
            status_summary,
        )
    if traffic_light == "紅燈":
        return (
            commitment_text + "今天以恢復或非常輕的維持量為主，不安排衝強度。",
            traffic_light_reason,
            status_summary,
        )
    if yesterday_blocker == "work":
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "今天把訓練縮成 20-30 分鐘的最小版本，先完成再說。",
            "昨晚 check-out 顯示主要阻礙是工作，中斷風險高時先追求可完成性。",
            status_summary,
        )
    if yesterday_training_quality_signal == "fatigue_heavy":
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "昨天那堂課疲勞成本偏高、收益有限，今天只做恢復或最小版本。",
            _training_quality_reason(yesterday_training_quality),
            status_summary,
        )
    if yesterday_training_quality_signal == "poor":
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "昨天訓練品質偏低，今天只抓主要刺激，不追總量。",
            _training_quality_reason(yesterday_training_quality),
            status_summary,
        )
    if yesterday_training_status == "no":
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "今天補回訓練節奏即可，但只做最小版本，不需要追趕進度。",
            "昨晚沒有完成訓練，今天先恢復一致性，避免用補課心態加量。",
            status_summary,
        )
    if yesterday_training_status == "partial":
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "今天先把主要動作做完整，其他內容維持簡短。",
            "昨晚只完成部分訓練，今天優先補主菜，不追求總量。",
            status_summary,
        )
    if traffic_light == "黃燈":
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "今天以維持版本完成即可，不額外加量。",
            traffic_light_reason,
            status_summary,
        )
    if not planned_training_day and training_target_days is not None and workouts_completed >= training_target_days:
        return (
            commitment_text + "今天不是主要訓練日，先以步行、活動度或恢復為主。",
            "今天沒有排主要 session，而且本週訓練頻率已接近目標。",
            status_summary,
        )
    if training_target_days is not None and workouts_completed < training_target_days:
        if whoop_freshness_days is not None and whoop_freshness_days <= 1 and recovery_level == "高":
            return (
                commitment_text + _session_prefix(planned_training_day, planned_session_label) + "今天適合完成本週主要訓練。",
                "今天恢復不錯，而且本週訓練次數尚未達標。",
                status_summary,
            )
        return (
            commitment_text + _session_prefix(planned_training_day, planned_session_label) + "如果今天狀態普通，請完成本週的最小版本訓練。",
            "本週訓練次數尚未達標，但目前採保守推進。",
            status_summary,
        )
    return (
        commitment_text + _session_prefix(planned_training_day, planned_session_label) + "今天以維持或恢復為主，不需要為了湊次數加練。",
        "本週訓練頻率已接近或達到目標。",
        status_summary,
    )


def _nutrition_focus(
    *,
    goal_priority_order: list[str],
    goal_type: str | None,
    protein_target_g: float | None,
    social_flag: bool,
    yesterday_nutrition_status: str | None,
    yesterday_blocker: str | None,
) -> str:
    prefix = f"今天蛋白質目標優先，至少 {int(protein_target_g)} g。" if protein_target_g is not None else "今天先維持規律飲食。"
    if _aesthetic_first(goal_priority_order):
        suffix = "所有飲食決策先服務體態：保蛋白、守總量、避免多餘熱量。"
    elif goal_type == "fat_loss":
        suffix = "以高蛋白、穩定總量為主。"
    elif goal_type == "muscle_gain":
        suffix = "優先確保足夠蛋白質與訓練前後補給。"
    elif goal_type == "recovery_first":
        suffix = "先吃得規律，避免因疲勞而亂吃或漏吃。"
    else:
        suffix = "保持可持續、容易執行的選擇。"
    if yesterday_nutrition_status == "no":
        suffix += " 昨天飲食沒有守住，今天先把第一餐和蛋白質固定好。"
    elif yesterday_nutrition_status == "partial":
        suffix += " 昨天只做到部分，今天優先把蛋白質與正餐節奏補齊。"
    if yesterday_blocker == "work":
        suffix += " 工作干擾高時，優先選擇省決策成本的固定餐。"
    if social_flag:
        suffix += " 今天有社交飲食訊號，先守住蛋白質與份量。"
    return f"{prefix} {suffix}"


def _recovery_focus(
    *,
    goal_priority_order: list[str],
    sleep_target_min: float | None,
    fatigue_flag: bool,
    yesterday_sleep_status: str | None,
    yesterday_blocker: str | None,
    whoop_freshness_days: int | None,
    whoop_has_sleep_data: bool,
) -> str:
    if sleep_target_min is not None:
        base = f"今晚目標睡眠 {int(sleep_target_min)} 分鐘。"
    else:
        base = "今晚優先比平常更早上床。"
    if _aesthetic_first(goal_priority_order):
        base += " 恢復是維持體態線條與表現的必要條件。"
    if yesterday_sleep_status == "no":
        return base + " 昨晚睡前準備沒有守住，今晚先把上床時間提早。"
    if yesterday_sleep_status == "partial":
        return base + " 昨晚只做到部分，今晚先減少拖晚睡的干擾。"
    if fatigue_flag or yesterday_blocker == "fatigue":
        return base + " 你有疲勞訊號，今天更要保留恢復資源。"
    if not whoop_has_sleep_data:
        return base + " 今天的 Whoop 缺 sleep 欄位，恢復判斷會比平常更保守。"
    if whoop_freshness_days is None or whoop_freshness_days > 3:
        return base + " 由於 Whoop 不是最新，今天的恢復建議採保守版本。"
    if yesterday_blocker == "work":
        return base + " 昨天工作壓力偏高，今晚先守住收工與放鬆節奏。"
    return base + " 先把睡眠與節奏穩住。"


def _top_tasks(
    *,
    goal_priority_order: list[str],
    traffic_light: str,
    training_recommendation: str,
    nutrition_focus: str,
    recovery_focus: str,
    planned_training_day: bool,
    planned_session_label: str | None,
    today_training_commitments: list[str],
    protein_target_g: int | None,
    sleep_target_min: int | None,
    yesterday_training_status: str | None,
    yesterday_blocker: str | None,
    yesterday_training_quality_signal: str | None,
    training_target_days: int | None,
    workouts_completed: int,
) -> list[str]:
    commitment_suffix = _commitment_task_suffix(today_training_commitments)
    if _aesthetic_first(goal_priority_order) and _capability_output_day(today_training_commitments) and not planned_training_day:
        training_task = "把今天既定的能力型輸出當主要訓練，其他只做恢復，不再額外加碼。"
    elif traffic_light == "紅燈" or yesterday_blocker == "fatigue":
        training_task = "今天先做恢復版行程，例如步行、伸展或非常輕的維持量。"
    elif yesterday_blocker == "work":
        training_task = _task_prefix(planned_training_day, planned_session_label) + "先完成 20-30 分鐘的最小版本訓練，避免今天再被工作切碎。"
    elif yesterday_training_quality_signal == "fatigue_heavy":
        training_task = _task_prefix(planned_training_day, planned_session_label) + "昨天那堂課疲勞成本偏高，今天只做恢復或最小版本。"
    elif yesterday_training_quality_signal == "poor":
        training_task = _task_prefix(planned_training_day, planned_session_label) + "昨天訓練品質偏低，今天先把主要刺激做扎實，不補總量。"
    elif yesterday_training_status == "no":
        training_task = _task_prefix(planned_training_day, planned_session_label) + "今天把訓練節奏補回來，但只做最小版本，不補課。"
    elif yesterday_training_status == "partial":
        training_task = _task_prefix(planned_training_day, planned_session_label) + "今天先完成主要動作，其他內容保持精簡。"
    else:
        training_task = (
            _task_prefix(planned_training_day, planned_session_label)
            + f"完成本週第 {workouts_completed + 1}/{training_target_days} 次訓練的最小版本。"
            if training_target_days is not None and workouts_completed < training_target_days
            else training_recommendation
        )
    training_task += commitment_suffix
    nutrition_task = (
        f"今天至少吃到 {int(protein_target_g)} g 蛋白質。"
        if protein_target_g is not None
        else "今天至少完成一筆清楚的飲食記錄。"
    )
    recovery_task = (
        f"今晚確保至少 {int(sleep_target_min)} 分鐘睡眠。"
        if sleep_target_min is not None
        else recovery_focus
    )
    return [training_task, nutrition_task, recovery_task]


def _traffic_light(
    *,
    recovery_level: str,
    injury_flag: bool,
    fatigue_flag: bool,
    today_checkin: dict[str, Any] | None,
    yesterday_sleep_status: str | None,
    yesterday_blocker: str | None,
    sleep_total_min: int | None,
    sleep_target_min: float | None,
    whoop_freshness_days: int | None,
) -> tuple[str, str]:
    fatigue = _checkin_int(today_checkin, "fatigue")
    stress = _checkin_int(today_checkin, "stress")
    sleep_hours = _checkin_float(today_checkin, "sleep_hours")
    soreness_area = _checkin_text(today_checkin, "soreness_area")

    red_reasons: list[str] = []
    yellow_reasons: list[str] = []

    if injury_flag or yesterday_blocker == "pain":
        red_reasons.append("疼痛或受傷訊號存在")
    if recovery_level == "低":
        red_reasons.append("Whoop recovery 偏低")
    elif recovery_level == "中":
        yellow_reasons.append("Whoop recovery 中等")

    if fatigue_flag:
        yellow_reasons.append("有效中的 note 顯示疲勞")
    if fatigue is not None:
        if fatigue >= 8:
            red_reasons.append(f"主觀疲勞 {fatigue}/10")
        elif fatigue >= 5:
            yellow_reasons.append(f"主觀疲勞 {fatigue}/10")
    if stress is not None:
        if stress >= 8:
            red_reasons.append(f"行程壓力 {stress}/10")
        elif stress >= 6:
            yellow_reasons.append(f"行程壓力 {stress}/10")

    if sleep_hours is not None:
        if sleep_hours < 5.5:
            red_reasons.append(f"睡眠只有 {sleep_hours:g} 小時")
        elif sleep_target_min is not None and sleep_hours * 60 < sleep_target_min * 0.85:
            yellow_reasons.append(f"睡眠 {sleep_hours:g} 小時，低於目標")
    elif sleep_total_min is not None and sleep_target_min is not None and sleep_total_min < sleep_target_min * 0.8:
        yellow_reasons.append("Whoop 睡眠明顯低於目標")

    if yesterday_sleep_status == "no":
        red_reasons.append("昨晚睡前準備未完成")
    elif yesterday_sleep_status == "partial":
        yellow_reasons.append("昨晚睡前準備只完成部分")

    if yesterday_blocker == "fatigue":
        red_reasons.append("昨晚主要阻礙是疲勞")
    elif yesterday_blocker == "work":
        yellow_reasons.append("昨晚主要阻礙是工作")

    if soreness_area and soreness_area not in {"none", "無", "-", "no"}:
        yellow_reasons.append(f"有痠痛部位：{soreness_area}")

    if red_reasons:
        return "紅燈", "；".join(red_reasons[:3])

    if (
        recovery_level == "高"
        and (fatigue is None or fatigue <= 4)
        and (stress is None or stress <= 5)
        and (sleep_hours is None or sleep_hours >= 6.5)
        and not yellow_reasons
        and (whoop_freshness_days is None or whoop_freshness_days <= 1)
    ):
        return "綠燈", "恢復不錯，主觀疲勞與壓力都在可推進區間"

    if yellow_reasons:
        return "黃燈", "；".join(yellow_reasons[:3])

    return "黃燈", "資訊仍不完整，今天先以維持版本判讀"


def _status_summary_from_light(traffic_light: str) -> str:
    mapping = {
        "綠燈": "綠燈：適合推進",
        "黃燈": "黃燈：適合維持",
        "紅燈": "紅燈：適合恢復",
    }
    return mapping.get(traffic_light, "黃燈：適合維持")


def _checkin_status(*, today_checkin: dict[str, Any] | None) -> tuple[str, str | None]:
    if today_checkin is None:
        return (
            "未記錄",
            "今早可用 /check_in weight_kg=78.2 sleep_hours=6.5 fatigue=4 stress=5 training=wing_chun 補上今日狀態。",
        )

    training = ", ".join(_checkin_training_commitments(today_checkin)) or "-"
    summary = (
        f"已記錄（體重={_checkin_value(today_checkin, 'weight_kg', 'kg')}，"
        f"睡眠={_checkin_value(today_checkin, 'sleep_hours', 'h')}，"
        f"疲勞={today_checkin.get('fatigue') or '-'}，"
        f"壓力={today_checkin.get('stress') or '-'}，"
        f"訓練={training}）"
    )
    return summary, None


def _checkin_value(checkin: dict[str, Any], field_name: str, suffix: str) -> str:
    value = checkin.get(field_name)
    if value in {None, ""}:
        return "-"
    if isinstance(value, (int, float)):
        return f"{value:g}{suffix}"
    return f"{value}{suffix}"


def _checkin_int(checkin: dict[str, Any] | None, field_name: str) -> int | None:
    if checkin is None:
        return None
    value = checkin.get(field_name)
    return int(value) if isinstance(value, (int, float)) else None


def _checkin_float(checkin: dict[str, Any] | None, field_name: str) -> float | None:
    if checkin is None:
        return None
    value = checkin.get(field_name)
    return float(value) if isinstance(value, (int, float)) else None


def _checkin_text(checkin: dict[str, Any] | None, field_name: str) -> str | None:
    if checkin is None:
        return None
    value = checkin.get(field_name)
    return value if isinstance(value, str) else None


def _checkin_training_commitments(checkin: dict[str, Any] | None) -> list[str]:
    if checkin is None:
        return []
    value = checkin.get("training_commitments")
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item]


def _commitment_prefix(training_commitments: list[str]) -> str:
    if not training_commitments:
        return ""
    labels = {
        "wing_chun": "今天有詠春安排。",
        "f45": "今天有 F45 安排。",
        "competition": "今天有比賽或運動輸出安排。",
        "lift": "今天有重訓安排。",
        "cardio": "今天有有氧安排。",
    }
    parts = [labels[item] for item in training_commitments if item in labels]
    return (" ".join(parts[:2]) + " ") if parts else ""


def _capability_output_day(training_commitments: list[str]) -> bool:
    return any(item in {"wing_chun", "competition", "f45", "cardio"} for item in training_commitments)


def _commitment_task_suffix(training_commitments: list[str]) -> str:
    if "wing_chun" in training_commitments:
        return " 若晚上有詠春，請把額外加碼拿掉。"
    if "f45" in training_commitments:
        return " 若今天會去 F45，請把它當主要輸出，不額外堆量。"
    if "competition" in training_commitments:
        return " 若今天有比賽或高輸出活動，請保留體力給主項。"
    return ""


def _has_keywords(notes: list[dict[str, Any]], keywords: list[str]) -> bool:
    corpus = " ".join(
        f"{note.get('category', '')} {note.get('text', '')} {' '.join(note.get('tags', []))}".strip()
        for note in notes
    )
    corpus = corpus.lower()
    return any(keyword.lower() in corpus for keyword in keywords)


def _checkout_status(*, yesterday_checkout: dict[str, Any] | None) -> tuple[str, str | None]:
    if yesterday_checkout is None:
        return (
            "未記錄",
            "昨晚尚未登錄，今早請用 /check_out yesterday training=yes|partial|no nutrition=yes|partial|no blocker=work 補記。",
        )

    training = yesterday_checkout.get("training_status") or "-"
    nutrition = yesterday_checkout.get("nutrition_status") or "-"
    sleep = yesterday_checkout.get("sleep_status") or "-"
    blocker = yesterday_checkout.get("blocker") or "-"
    summary = f"已記錄（訓練={training}，飲食={nutrition}，睡前準備={sleep}，阻礙={blocker}）"
    return summary, None


def _training_quality_status(*, yesterday_training_quality: dict[str, Any] | None) -> str:
    if yesterday_training_quality is None:
        return "未記錄"
    session = _training_quality_session_label(yesterday_training_quality.get("session_type"))
    quality = yesterday_training_quality.get("quality_score") or "-"
    stimulus = _training_quality_level_label(yesterday_training_quality.get("stimulus"))
    fatigue_cost = _training_quality_level_label(yesterday_training_quality.get("fatigue_cost"))
    return f"已記錄（{session}，品質={quality}/5，刺激={stimulus}，疲勞成本={fatigue_cost}）"


def _checkout_field(checkout: dict[str, Any] | None, field_name: str) -> str | None:
    if checkout is None:
        return None
    value = checkout.get(field_name)
    if isinstance(value, str):
        return value
    return None


def _training_quality_signal(entry: dict[str, Any] | None) -> str | None:
    if entry is None:
        return None
    score = entry.get("quality_score")
    stimulus = entry.get("stimulus")
    fatigue_cost = entry.get("fatigue_cost")
    if not isinstance(score, int):
        return None
    if fatigue_cost == "high" and (score <= 3 or stimulus != "high"):
        return "fatigue_heavy"
    if score <= 2:
        return "poor"
    if score >= 4 and stimulus in {"medium", "high"} and fatigue_cost != "high":
        return "effective"
    return "neutral"


def _training_quality_reason(entry: dict[str, Any] | None) -> str:
    if entry is None:
        return "昨天的訓練品質沒有明確記錄，今天先保守判讀。"
    session = _training_quality_session_label(entry.get("session_type"))
    quality = entry.get("quality_score") or "-"
    stimulus = _training_quality_level_label(entry.get("stimulus"))
    fatigue_cost = _training_quality_level_label(entry.get("fatigue_cost"))
    return f"昨天的 {session} 品質 {quality}/5，刺激={stimulus}，疲勞成本={fatigue_cost}，今天避免用加量補償。"


def _training_quality_session_label(value: Any) -> str:
    labels = {
        "lift": "重訓 / 無氧",
        "cardio": "有氧",
        "f45": "F45",
        "wing_chun": "詠春",
        "competition": "比賽 / 球類",
        "recovery": "恢復 / mobility",
        "other": "其他",
    }
    if isinstance(value, str):
        return labels.get(value, value)
    return "-"


def _training_quality_level_label(value: Any) -> str:
    labels = {
        "low": "低",
        "medium": "中",
        "high": "高",
    }
    if isinstance(value, str):
        return labels.get(value, value)
    return "-"


def _planned_session_label(training_structure: dict[str, Any], weekday_code: str) -> str | None:
    preferred_days = training_structure.get("preferred_days", [])
    if weekday_code not in preferred_days:
        return None
    index = preferred_days.index(weekday_code)
    session_labels = training_structure.get("session_labels", [])
    if index < len(session_labels):
        return session_labels[index]

    split = training_structure.get("split")
    defaults = {
        "full_body": ["full_body_1", "full_body_2", "full_body_3"],
        "upper_lower": ["upper_a", "lower_a", "upper_b", "lower_b"],
        "push_pull_legs": ["push", "pull", "legs", "upper", "lower"],
    }
    labels = defaults.get(split or "", [])
    if index < len(labels):
        return labels[index]
    return None


def _session_prefix(planned_training_day: bool, planned_session_label: str | None) -> str:
    if planned_training_day and planned_session_label:
        return f"今天計畫 session 是 {planned_session_label}。"
    if planned_training_day:
        return "今天是計畫訓練日。"
    return ""


def _task_prefix(planned_training_day: bool, planned_session_label: str | None) -> str:
    if planned_training_day and planned_session_label:
        return f"先完成 {planned_session_label} 的安排，"
    return ""


def _reminder_preview(goal: dict[str, Any]) -> list[str]:
    reminders = goal.get("reminder_plan", {})
    entries: list[str] = []
    if reminders.get("training_time"):
        entries.append(f"{reminders['training_time']} 訓練提醒")
    if reminders.get("protein_time"):
        entries.append(f"{reminders['protein_time']} 蛋白質提醒")
    if reminders.get("sleep_winddown_time"):
        entries.append(f"{reminders['sleep_winddown_time']} 睡前提醒")
    if reminders.get("whoop_import_time"):
        entries.append(f"{reminders['whoop_import_time']} Whoop 提醒")
    return entries
