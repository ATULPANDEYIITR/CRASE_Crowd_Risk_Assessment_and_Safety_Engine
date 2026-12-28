"""Validated request and response contracts for CRASE."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

EventType = Literal["concert", "sports", "religious", "civic", "transport", "other"]
CrowdProfile = Literal["general", "family", "mixed_age", "high_energy", "accessibility_needs"]
WeatherRisk = Literal["none", "moderate", "severe"]
RiskLevel = Literal["low", "guarded", "high", "critical"]


class AssessmentRequest(BaseModel):
    """Operational conditions used by the deterministic screening model."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    event_name: str = Field(min_length=3, max_length=120)
    event_type: EventType = "other"
    expected_attendees: int = Field(ge=1, le=500_000)
    venue_area_m2: float = Field(ge=0.1, le=10_000_000)
    entry_points: int = Field(ge=1, le=500)
    exit_points: int = Field(ge=1, le=500)
    entry_capacity_persons_per_minute: float = Field(ge=0.1, le=100_000)
    exit_capacity_persons_per_minute: float = Field(ge=0.1, le=100_000)
    on_site_staff: int = Field(ge=0, le=20_000)
    trained_safety_staff: int = Field(ge=0, le=20_000)
    peak_arrival_share: float = Field(ge=0.05, le=1.0)
    public_address_coverage_pct: float = Field(ge=0, le=100)
    crowd_profile: CrowdProfile = "general"
    weather_risk: WeatherRisk = "none"
    alcohol_present: bool = False
    prior_crowd_incidents: bool = False
    first_aid_team_present: bool = True
    emergency_plan_reviewed: bool = True
    accessibility_plan_ready: bool = True
    counterflow_expected: bool = False

    @model_validator(mode="after")
    def validate_staffing(self) -> AssessmentRequest:
        if self.trained_safety_staff > self.on_site_staff:
            raise ValueError("trained_safety_staff cannot exceed on_site_staff")
        return self


class RiskFactor(BaseModel):
    code: str
    label: str
    points: int = Field(ge=0)
    detail: str


class AssessmentResult(BaseModel):
    """Persisted and API-facing result of one screening assessment."""

    model_config = ConfigDict(extra="forbid")

    id: str
    created_at: datetime
    inputs: AssessmentRequest
    event_name: str
    event_type: EventType
    expected_attendees: int
    venue_area_m2: float
    density_persons_per_m2: float
    entry_utilization_pct: float
    estimated_egress_minutes: float
    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    factors: list[RiskFactor]
    recommendations: list[str]
    screening_notes: list[str]


class AssessmentList(BaseModel):
    items: list[AssessmentResult]
    total: int


class ScenarioDefinition(BaseModel):
    """Stress-case adjustments applied to a validated baseline assessment."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=3, max_length=80)
    attendance_multiplier: float = Field(default=1.0, ge=0.1, le=2.0)
    area_multiplier: float = Field(default=1.0, ge=0.5, le=1.5)
    entry_capacity_multiplier: float = Field(default=1.0, ge=0.25, le=2.0)
    exit_capacity_multiplier: float = Field(default=1.0, ge=0.25, le=2.0)
    staff_multiplier: float = Field(default=1.0, ge=0.0, le=2.0)
    weather_risk: WeatherRisk | None = None
    counterflow_expected: bool | None = None


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline: AssessmentRequest
    scenarios: list[ScenarioDefinition] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def unique_scenario_names(self) -> ScenarioRequest:
        names = [scenario.name.casefold() for scenario in self.scenarios]
        if len(names) != len(set(names)):
            raise ValueError("scenario names must be unique")
        return self


class ScenarioResult(BaseModel):
    name: str
    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    delta_from_baseline: int
    density_persons_per_m2: float
    entry_utilization_pct: float
    estimated_egress_minutes: float
    factors: list[RiskFactor]
    recommendations: list[str]


class ScenarioComparison(BaseModel):
    baseline: ScenarioResult
    scenarios: list[ScenarioResult]
    screening_note: str


class AuditEvent(BaseModel):
    sequence: int
    created_at: datetime
    action: Literal["assessment.created", "assessment.deleted"]
    assessment_id: str
    payload: dict[str, object]
    previous_hash: str
    event_hash: str


class AuditTrailResponse(BaseModel):
    verified: bool
    total_events: int
    head_hash: str
    events: list[AuditEvent]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "CRASE"
    version: str


class DailyAssessmentMetric(BaseModel):
    """Daily aggregate for persisted screening assessments."""

    day: date
    total: int = Field(ge=0)
    average_risk_score: float | None = None
    high_critical: int = Field(ge=0)


class AnalyticsOverview(BaseModel):
    """Bounded reporting view over the persisted assessment history."""

    window_days: int = Field(ge=1, le=365)
    start_date: date
    end_date: date
    total_assessments: int = Field(ge=0)
    average_risk_score: float | None = None
    high_critical_count: int = Field(ge=0)
    risk_distribution: dict[RiskLevel, int]
    daily_trend: list[DailyAssessmentMetric]
