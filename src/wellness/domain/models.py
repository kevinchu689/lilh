from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator


TrustedNote = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
UntrustedText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20000)]


class FoodEstimate(BaseModel):
    description: str
    grams: float | None = None
    kcal: float | None = None
    protein_g: float | None = None
    carb_g: float | None = None
    fat_g: float | None = None
    fiber_g: float | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class MealCreate(BaseModel):
    user_id: int
    eaten_at: int
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"]
    description: str
    kcal: float | None = None
    protein_g: float | None = None
    carb_g: float | None = None
    fat_g: float | None = None
    fiber_g: float | None = None
    source: Literal["text", "photo", "manual"] = "text"
    photo_id: int | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    created_at: int


class WorkoutSetCreate(BaseModel):
    exercise: str
    set_index: int = Field(ge=1)
    reps: int | None = Field(default=None, ge=1)
    weight_kg: float | None = Field(default=None, ge=0)
    rir: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = None


class WorkoutCreate(BaseModel):
    user_id: int
    started_at: int
    ended_at: int | None = None
    category: Literal["lift", "cardio", "mobility", "sport", "other"] = "other"
    rpe: int | None = Field(default=None, ge=1, le=10)
    notes: str | None = None
    created_at: int
    sets: list[WorkoutSetCreate] = Field(default_factory=list)


class ScheduleEventCreate(BaseModel):
    user_id: int
    start_ts: int
    end_ts: int
    category: str | None = None
    label: str
    created_at: int

    @field_validator("end_ts")
    @classmethod
    def validate_range(cls, end_ts: int, info: object) -> int:
        start_ts = info.data.get("start_ts")
        if start_ts is not None and end_ts <= start_ts:
            raise ValueError("end_ts must be greater than start_ts")
        return end_ts


class GoalSummary(BaseModel):
    metric: str
    target: float
    direction: Literal["lte", "gte", "eq"]
    current: float | None = None


class SleepWindow(BaseModel):
    mean_min: int | None = None
    mean_hrv: float | None = None
    mean_rhr: int | None = None


class RecoveryWindow(BaseModel):
    mean_recovery: float | None = None
    mean_strain: float | None = None


class BodyWindow(BaseModel):
    weight_kg_current: float | None = None
    weight_kg_trend: float | None = None
    bf_pct_current: float | None = None
    bf_pct_trend: float | None = None


class NutritionWindow(BaseModel):
    mean_kcal: float | None = None
    mean_protein_g: float | None = None


class TrainingWindow(BaseModel):
    n_sessions: int = 0
    mean_rpe: float | None = None
    total_volume_kg: float | None = None


class GoalReportPayload(BaseModel):
    period_start: date
    period_end: date
    goals: list[GoalSummary] = Field(default_factory=list)
    sleep: SleepWindow = Field(default_factory=SleepWindow)
    recovery: RecoveryWindow = Field(default_factory=RecoveryWindow)
    body: BodyWindow = Field(default_factory=BodyWindow)
    nutrition: NutritionWindow = Field(default_factory=NutritionWindow)
    training: TrainingWindow = Field(default_factory=TrainingWindow)
    notes: list[TrustedNote] = Field(default_factory=list)


class InBodyOCRResult(BaseModel):
    raw_text: UntrustedText
    weight_kg: float | None = None
    body_fat_pct: float | None = None
    skeletal_muscle_kg: float | None = None


class WhoopDailyCreate(BaseModel):
    date: date
    recovery_score: int | None = Field(default=None, ge=0, le=100)
    hrv_ms: float | None = Field(default=None, ge=0)
    rhr_bpm: int | None = Field(default=None, ge=0)
    sleep_performance: int | None = Field(default=None, ge=0, le=100)
    sleep_total_min: int | None = Field(default=None, ge=0)
    day_strain: float | None = Field(default=None, ge=0)
    kilojoules: float | None = Field(default=None, ge=0)
    source_hash: str
