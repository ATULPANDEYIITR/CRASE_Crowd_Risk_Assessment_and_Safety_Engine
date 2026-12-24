"""API and persistence integration tests."""


def valid_payload():
    return {
        "event_name": "Regional sports final",
        "event_type": "sports",
        "expected_attendees": 1_200,
        "venue_area_m2": 3_000,
        "entry_points": 4,
        "exit_points": 4,
        "entry_capacity_persons_per_minute": 250,
        "exit_capacity_persons_per_minute": 300,
        "on_site_staff": 30,
        "trained_safety_staff": 18,
        "peak_arrival_share": 0.35,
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


def test_health_endpoint_and_security_headers(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_dashboard_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "CRASE" in response.text
    assert "/static/app.js" in response.text


def test_create_get_list_and_delete_assessment(client):
    created = client.post("/api/v1/assessments", json=valid_payload())
    assert created.status_code == 201
    data = created.json()
    assert data["event_name"] == "Regional sports final"
    assert 0 <= data["risk_score"] <= 100
    assert data["risk_level"] in {"low", "guarded", "high", "critical"}
    assert data["id"]
    assert data["inputs"]["expected_attendees"] == 1_200
    assert data["inputs"]["trained_safety_staff"] == 18

    fetched = client.get(f"/api/v1/assessments/{data['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == data["id"]

    listing = client.get("/api/v1/assessments?limit=5")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["id"] == data["id"]

    deleted = client.delete(f"/api/v1/assessments/{data['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/assessments/{data['id']}").status_code == 404
    assert client.get("/api/v1/assessments").json()["total"] == 0


def test_invalid_payload_returns_validation_error(client):
    payload = valid_payload()
    payload["expected_attendees"] = 0
    response = client.post("/api/v1/assessments", json=payload)
    assert response.status_code == 422


def test_staff_consistency_error_returns_422(client):
    payload = valid_payload()
    payload["trained_safety_staff"] = payload["on_site_staff"] + 1
    response = client.post("/api/v1/assessments", json=payload)
    assert response.status_code == 422


def test_delete_unknown_assessment_returns_404(client):
    assert client.delete("/api/v1/assessments/missing").status_code == 404


def test_unknown_assessment_returns_404(client):
    response = client.get("/api/v1/assessments/not-a-real-id")
    assert response.status_code == 404


def test_listing_limit_is_bounded(client):
    assert client.get("/api/v1/assessments?limit=101").status_code == 422
