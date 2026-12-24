"""SQLite persistence coverage."""

from datetime import UTC, datetime

from src.crase.repository import AssessmentRepository
from src.crase.schemas import AssessmentResult


def test_assessment_survives_repository_recreation(tmp_path):
    database = tmp_path / "persistent.sqlite3"
    first = AssessmentRepository(database)
    first.initialize()
    item = AssessmentResult(
        id="record-1",
        created_at=datetime.now(UTC),
        inputs={
            "event_name": "Persistence check",
            "event_type": "other",
            "expected_attendees": 10,
            "venue_area_m2": 100,
            "entry_points": 1,
            "exit_points": 1,
            "entry_capacity_persons_per_minute": 10,
            "exit_capacity_persons_per_minute": 10,
            "on_site_staff": 1,
            "trained_safety_staff": 1,
            "peak_arrival_share": 0.5,
            "public_address_coverage_pct": 100,
            "crowd_profile": "general",
            "weather_risk": "none",
            "alcohol_present": False,
            "prior_crowd_incidents": False,
            "first_aid_team_present": True,
            "emergency_plan_reviewed": True,
            "accessibility_plan_ready": True,
            "counterflow_expected": False,
        },
        event_name="Persistence check",
        event_type="other",
        expected_attendees=10,
        venue_area_m2=100,
        density_persons_per_m2=0.1,
        entry_utilization_pct=1,
        estimated_egress_minutes=1,
        risk_score=0,
        risk_level="low",
        factors=[],
        recommendations=["Maintain controls."],
        screening_notes=["Screening only."],
    )
    first.save(item)

    reopened = AssessmentRepository(database)
    reopened.initialize()
    assert reopened.get("record-1").event_name == "Persistence check"
    assert reopened.get("record-1").inputs.expected_attendees == 10
    items, total = reopened.list(limit=5)
    assert total == 1
    assert items[0].id == "record-1"
