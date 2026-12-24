"""Advanced CRASE scenario, export and audit-trail integration tests."""

import csv
import io
import sqlite3

from src.crase.api import _spreadsheet_safe


def baseline_payload():
    return {
        "event_name": "Stadium planning exercise",
        "event_type": "sports",
        "expected_attendees": 10_000,
        "venue_area_m2": 12_000,
        "entry_points": 4,
        "exit_points": 4,
        "entry_capacity_persons_per_minute": 2_000,
        "exit_capacity_persons_per_minute": 1_000,
        "on_site_staff": 100,
        "trained_safety_staff": 50,
        "peak_arrival_share": 0.45,
        "public_address_coverage_pct": 95,
        "crowd_profile": "family",
        "weather_risk": "none",
        "alcohol_present": False,
        "prior_crowd_incidents": False,
        "first_aid_team_present": True,
        "emergency_plan_reviewed": True,
        "accessibility_plan_ready": True,
        "counterflow_expected": False,
    }


def test_scenario_comparison_exposes_delta_and_changed_metrics(client):
    response = client.post(
        "/api/v1/scenarios/compare",
        json={
            "baseline": baseline_payload(),
            "scenarios": [
                {
                    "name": "Crowd surge",
                    "attendance_multiplier": 2.0,
                    "area_multiplier": 0.5,
                    "entry_capacity_multiplier": 0.25,
                    "exit_capacity_multiplier": 0.25,
                    "staff_multiplier": 0.5,
                    "weather_risk": "moderate",
                    "counterflow_expected": True,
                },
                {
                    "name": "Weather escalation",
                    "weather_risk": "severe",
                    "counterflow_expected": True,
                },
            ],
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["scenarios"]) == 2
    assert data["baseline"]["name"] == "Baseline"
    surge = data["scenarios"][0]
    assert surge["name"] == "Crowd surge"
    assert surge["risk_score"] > data["baseline"]["risk_score"]
    assert surge["delta_from_baseline"] == surge["risk_score"] - data["baseline"]["risk_score"]
    assert surge["density_persons_per_m2"] > data["baseline"]["density_persons_per_m2"]
    assert data["screening_note"].startswith("Scenarios are deterministic")


def test_scenarios_reject_duplicate_names(client):
    response = client.post(
        "/api/v1/scenarios/compare",
        json={
            "baseline": baseline_payload(),
            "scenarios": [{"name": "Peak case"}, {"name": "peak case"}],
        },
    )
    assert response.status_code == 422


def test_scenarios_reject_adjustments_outside_validated_baseline_range(client):
    baseline = baseline_payload()
    baseline["expected_attendees"] = 500_000
    response = client.post(
        "/api/v1/scenarios/compare",
        json={
            "baseline": baseline,
            "scenarios": [{"name": "Out of range", "attendance_multiplier": 2.0}],
        },
    )
    assert response.status_code == 422


def test_audit_chain_records_creation_and_deletion(client):
    created = client.post("/api/v1/assessments", json=baseline_payload())
    assert created.status_code == 201
    assessment_id = created.json()["id"]

    first = client.get("/api/v1/audit")
    assert first.status_code == 200
    assert first.json()["verified"] is True
    assert first.json()["total_events"] == 1
    assert first.json()["events"][0]["action"] == "assessment.created"

    deleted = client.delete(f"/api/v1/assessments/{assessment_id}")
    assert deleted.status_code == 204

    second = client.get("/api/v1/audit")
    assert second.status_code == 200
    data = second.json()
    assert data["verified"] is True
    assert data["total_events"] == 2
    assert [event["action"] for event in data["events"]] == [
        "assessment.deleted",
        "assessment.created",
    ]
    assert data["events"][0]["previous_hash"] == data["events"][1]["event_hash"]


def test_audit_endpoint_detects_payload_tampering(client):
    created = client.post("/api/v1/assessments", json=baseline_payload())
    assert created.status_code == 201

    database_path = client.app.state.repository.database_path
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE audit_events SET payload = ? WHERE sequence = 1",
            ('{"action":"assessment.created","assessment_id":"tampered"}',),
        )

    audit = client.get("/api/v1/audit")
    assert audit.status_code == 200
    assert audit.json()["verified"] is False


def test_audit_detects_invalid_json_payload(client):
    created = client.post("/api/v1/assessments", json=baseline_payload())
    assert created.status_code == 201
    database_path = client.app.state.repository.database_path
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE audit_events SET payload = ? WHERE sequence = 1",
            ("not-json",),
        )
    response = client.get("/api/v1/audit")
    assert response.status_code == 200
    assert response.json()["verified"] is False


def test_csv_export_is_bounded_and_neutralizes_formula_text(client):
    payload = baseline_payload()
    payload["event_name"] = "=HYPERLINK(\"https://invalid.example\",\"click\")"
    created = client.post("/api/v1/assessments", json=payload)
    assert created.status_code == 201

    response = client.get("/api/v1/exports/assessments.csv")
    assert response.status_code == 200
    assert response.headers["content-disposition"].endswith('filename="crase-assessments.csv"')
    assert response.headers["x-exported-records"] == "1"
    records = list(csv.reader(io.StringIO(response.text)))
    assert records[0][0] == "assessment_id"
    assert records[1][2].startswith("'=")


def test_csv_export_rejects_unbounded_limits(client):
    response = client.get("/api/v1/exports/assessments.csv?limit=5001")
    assert response.status_code == 422


def test_csv_neutralizes_formula_after_leading_whitespace():
    assert _spreadsheet_safe("  =1+1") == "'  =1+1"
