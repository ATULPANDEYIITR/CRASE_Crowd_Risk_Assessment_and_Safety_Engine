"""Unit tests for deterministic crowd-risk scoring."""

from pydantic import ValidationError
import pytest

from src.crase.engine import evaluate_assessment
from src.crase.schemas import AssessmentRequest


def safe_payload(**overrides):
    values = {
        "event_name": "Community event",
        "event_type": "civic",
        "expected_attendees": 600,
        "venue_area_m2": 2_000,
        "entry_points": 4,
        "exit_points": 4,
        "entry_capacity_persons_per_minute": 300,
        "exit_capacity_persons_per_minute": 300,
        "on_site_staff": 20,
        "trained_safety_staff": 15,
        "peak_arrival_share": 0.2,
        "public_address_coverage_pct": 100,
        "crowd_profile": "general",
        "weather_risk": "none",
        "alcohol_present": False,
        "prior_crowd_incidents": False,
        "first_aid_team_present": True,
        "emergency_plan_reviewed": True,
        "accessibility_plan_ready": True,
        "counterflow_expected": False,
    }
    values.update(overrides)
    return AssessmentRequest(**values)


def test_low_pressure_event_has_low_score_and_baseline_action():
    result = evaluate_assessment(safe_payload())

    assert result["risk_score"] == 0
    assert result["risk_level"] == "low"
    assert result["density_persons_per_m2"] == 0.3
    assert result["estimated_egress_minutes"] == 2.0
    assert result["recommendations"]
    assert result["screening_notes"]


def test_high_pressure_event_is_capped_and_escalated():
    payload = safe_payload(
        event_name="High pressure event",
        expected_attendees=20_000,
        venue_area_m2=1_000,
        entry_points=1,
        exit_points=1,
        entry_capacity_persons_per_minute=100,
        exit_capacity_persons_per_minute=100,
        on_site_staff=10,
        trained_safety_staff=1,
        peak_arrival_share=0.8,
        public_address_coverage_pct=20,
        crowd_profile="accessibility_needs",
        weather_risk="severe",
        alcohol_present=True,
        prior_crowd_incidents=True,
        first_aid_team_present=False,
        emergency_plan_reviewed=False,
        accessibility_plan_ready=False,
        counterflow_expected=True,
    )

    result = evaluate_assessment(payload)

    assert result["risk_score"] == 100
    assert result["risk_level"] == "critical"
    assert result["factors"]
    assert result["recommendations"][0].startswith("Escalate this screening result")
    assert {"density", "ingress", "egress", "emergency_plan"}.issubset(
        {factor["code"] for factor in result["factors"]}
    )


def test_density_boundary_is_included_in_lower_band():
    result = evaluate_assessment(safe_payload(expected_attendees=800, venue_area_m2=1_000))
    density_factor = next((factor for factor in result["factors"] if factor["code"] == "density"), None)
    assert density_factor is None
    assert result["density_persons_per_m2"] == 0.8


def test_trained_staff_cannot_exceed_total_staff():
    with pytest.raises(ValidationError, match="trained_safety_staff"):
        safe_payload(on_site_staff=5, trained_safety_staff=6)


def test_extra_fields_are_rejected():
    with pytest.raises(ValidationError, match="extra_forbidden"):
        safe_payload(unapproved_score=100)


def test_invalid_capacity_and_attendance_are_rejected():
    with pytest.raises(ValidationError):
        safe_payload(expected_attendees=0)
    with pytest.raises(ValidationError):
        safe_payload(exit_capacity_persons_per_minute=0)
