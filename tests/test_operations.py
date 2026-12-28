"""Integration tests for action management, concurrency and audit integrity."""

from datetime import UTC, date, datetime

from src.crase.operations.repository import OperationsRepository


def action_payload(**overrides):
    payload = {
        "event_name": "City arena concert",
        "title": "Validate north entry queue layout",
        "description": "Confirm the queuing footprint and steward positions.",
        "owner_role": "safety_lead",
        "priority": "high",
        "due_date": "2000-01-01",
    }
    payload.update(overrides)
    return payload


def test_action_lifecycle_requires_resolution_and_preserves_audit(client):
    created_response = client.post("/api/v1/actions", json=action_payload())
    assert created_response.status_code == 201
    created = created_response.json()
    assert created["status"] == "open"
    assert created["version"] == 1

    started_response = client.patch(
        f"/api/v1/actions/{created['id']}",
        json={"expected_version": 1, "status": "in_progress"},
    )
    assert started_response.status_code == 200
    assert started_response.json()["version"] == 2

    incomplete_close = client.patch(
        f"/api/v1/actions/{created['id']}",
        json={"expected_version": 2, "status": "closed"},
    )
    assert incomplete_close.status_code == 409
    assert "resolution_note" in incomplete_close.json()["detail"]

    closed = client.patch(
        f"/api/v1/actions/{created['id']}",
        json={
            "expected_version": 2,
            "status": "closed",
            "resolution_note": "Queue plan reviewed and approved by the venue lead.",
        },
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"
    assert closed.json()["version"] == 3

    attempted_reopen = client.patch(
        f"/api/v1/actions/{created['id']}",
        json={"expected_version": 3, "status": "in_progress"},
    )
    assert attempted_reopen.status_code == 409

    audit = client.get("/api/v1/operations/audit?limit=10")
    assert audit.status_code == 200
    assert audit.json()["verified"] is True
    assert audit.json()["total_events"] == 3
    assert [event["action"] for event in audit.json()["events"]] == [
        "action.updated",
        "action.updated",
        "action.created",
    ]


def test_action_updates_reject_stale_versions(client):
    created = client.post("/api/v1/actions", json=action_payload()).json()
    response = client.patch(
        f"/api/v1/actions/{created['id']}",
        json={"expected_version": 7, "status": "in_progress"},
    )
    assert response.status_code == 409
    assert client.get(f"/api/v1/actions/{created['id']}").json()["version"] == 1


def test_action_transition_rules_and_input_validation(client):
    created = client.post("/api/v1/actions", json=action_payload()).json()
    invalid_transition = client.patch(
        f"/api/v1/actions/{created['id']}",
        json={
            "expected_version": 1,
            "status": "closed",
            "resolution_note": "A sufficiently detailed closure note.",
        },
    )
    assert invalid_transition.status_code == 409
    assert client.post(
        "/api/v1/actions",
        json=action_payload(unapproved_field="not accepted"),
    ).status_code == 422


def test_action_filters_and_summary_report_overdue_and_urgent_items(client):
    first = client.post("/api/v1/actions", json=action_payload()).json()
    second = client.post(
        "/api/v1/actions",
        json=action_payload(
            title="Confirm first-aid access route",
            priority="medium",
            due_date="2999-12-31",
        ),
    ).json()

    filtered = client.get("/api/v1/actions?priority=high&status=open&limit=10")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == first["id"]

    summary = client.get("/api/v1/operations/summary").json()
    assert summary["total"] == 2
    assert summary["by_status"]["open"] == 2
    assert summary["overdue_open"] == 1
    assert summary["urgent_open"] == 1

    page = client.get("/api/v1/actions?limit=1&offset=1").json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    assert page["items"][0]["id"] in {first["id"], second["id"]}


def test_actions_can_be_linked_to_an_existing_assessment(client):
    assessment_payload = {
        "event_name": "Linked event assessment",
        "event_type": "civic",
        "expected_attendees": 600,
        "venue_area_m2": 2000,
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
    assessment = client.post("/api/v1/assessments", json=assessment_payload).json()
    linked = client.post(
        "/api/v1/actions",
        json=action_payload(
            event_name="Linked event assessment",
            assessment_id=assessment["id"],
        ),
    )
    assert linked.status_code == 201
    assert linked.json()["assessment_id"] == assessment["id"]

    missing = client.post(
        "/api/v1/actions",
        json=action_payload(assessment_id="missing-assessment"),
    )
    assert missing.status_code == 404

    mismatch = client.post(
        "/api/v1/actions",
        json=action_payload(
            event_name="Different event",
            assessment_id=assessment["id"],
        ),
    )
    assert mismatch.status_code == 422


def test_operations_repository_summary_is_empty_for_new_database(tmp_path):
    from src.crase.repository import AssessmentRepository

    database = tmp_path / "operations.sqlite3"
    AssessmentRepository(database).initialize()
    repository = OperationsRepository(database)
    repository.initialize()

    summary = repository.summary()
    assert summary.total == 0
    assert summary.overdue_open == 0
    assert summary.urgent_open == 0
