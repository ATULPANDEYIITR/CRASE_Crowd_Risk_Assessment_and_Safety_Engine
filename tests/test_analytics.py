"""Tests for bounded assessment analytics."""

from src.crase.repository import AssessmentRepository


def assessment_payload(event_name, expected_attendees=600, **overrides):
    payload = {
        "event_name": event_name,
        "event_type": "civic",
        "expected_attendees": expected_attendees,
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
    payload.update(overrides)
    return payload


def test_analytics_returns_complete_zero_filled_window(client):
    response = client.get("/api/v1/analytics/overview?days=7")

    assert response.status_code == 200
    data = response.json()
    assert data["window_days"] == 7
    assert len(data["daily_trend"]) == 7
    assert data["total_assessments"] == 0
    assert data["average_risk_score"] is None
    assert data["high_critical_count"] == 0
    assert data["risk_distribution"] == {
        "low": 0,
        "guarded": 0,
        "high": 0,
        "critical": 0,
    }
    assert all(point["total"] == 0 for point in data["daily_trend"])


def test_analytics_aggregates_real_saved_assessments(client):
    low = client.post(
        "/api/v1/assessments",
        json=assessment_payload("Low pressure event"),
    )
    high = client.post(
        "/api/v1/assessments",
        json=assessment_payload(
            "High pressure event",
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
        ),
    )

    assert low.status_code == 201
    assert high.status_code == 201

    response = client.get("/api/v1/analytics/overview?days=30")
    assert response.status_code == 200
    data = response.json()
    assert data["total_assessments"] == 2
    assert data["average_risk_score"] == (
        low.json()["risk_score"] + high.json()["risk_score"]
    ) / 2
    assert data["high_critical_count"] == 1
    assert data["risk_distribution"]["low"] == 1
    assert data["risk_distribution"]["critical"] == 1

    today = data["end_date"]
    today_point = next(point for point in data["daily_trend"] if point["day"] == today)
    assert today_point["total"] == 2
    assert today_point["high_critical"] == 1


def test_analytics_rejects_out_of_range_window(client):
    assert client.get("/api/v1/analytics/overview?days=6").status_code == 422
    assert client.get("/api/v1/analytics/overview?days=366").status_code == 422


def test_repository_analytics_enforces_bounds(tmp_path):
    repository = AssessmentRepository(tmp_path / "analytics.sqlite3")
    repository.initialize()

    try:
        repository.analytics(days=0)
    except ValueError as error:
        assert "between 1 and 365" in str(error)
    else:
        raise AssertionError("Expected analytics window validation to fail.")
