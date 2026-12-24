"""Explainable, deterministic crowd-risk screening logic.

This model is a planning aid. Its score bands are conservative product
assumptions, not statutory crowd-density limits or an evacuation certification.
A competent local safety professional must validate site-specific conditions.
"""

from __future__ import annotations

from typing import Any

from src.crase.schemas import AssessmentRequest


def _risk_level(score: int) -> str:
    if score >= 70:
        return "critical"
    if score >= 45:
        return "high"
    if score >= 25:
        return "guarded"
    return "low"


def evaluate_assessment(payload: AssessmentRequest) -> dict[str, Any]:
    """Return a transparent risk score, contributing factors and actions."""

    density = payload.expected_attendees / payload.venue_area_m2
    peak_arrivals_per_minute = payload.expected_attendees * payload.peak_arrival_share / 30
    entry_utilization = peak_arrivals_per_minute / payload.entry_capacity_persons_per_minute * 100
    egress_minutes = payload.expected_attendees / payload.exit_capacity_persons_per_minute

    factors: list[dict[str, Any]] = []

    def add(code: str, label: str, points: int, detail: str) -> None:
        if points:
            factors.append({"code": code, "label": label, "points": points, "detail": detail})

    if density > 3.5:
        density_points = 38
        density_band = "above 3.5 persons/m²"
    elif density > 2.5:
        density_points = 28
        density_band = "above 2.5 to 3.5 persons/m²"
    elif density > 1.5:
        density_points = 18
        density_band = "above 1.5 to 2.5 persons/m²"
    elif density > 0.8:
        density_points = 8
        density_band = "above 0.8 to 1.5 persons/m²"
    else:
        density_points = 0
        density_band = "at or below 0.8 persons/m²"
    add(
        "density",
        "Planned crowd density",
        density_points,
        f"The attendance-to-area estimate is {density:.2f} persons/m² ({density_band}).",
    )

    if entry_utilization > 100:
        entry_points = 15
    elif entry_utilization > 80:
        entry_points = 8
    elif entry_utilization > 50:
        entry_points = 4
    else:
        entry_points = 0

    entry_configuration_points = (
        5 if payload.entry_points == 1 and payload.expected_attendees > 2_000 else 0
    )
    add(
        "entry_configuration",
        "Entry-point configuration",
        entry_configuration_points,
        f"{payload.entry_points} entry point(s) are declared for {payload.expected_attendees:,} attendees.",
    )

    exit_configuration_points = (
        5 if payload.exit_points <= 2 and payload.expected_attendees > 2_000 else 0
    )
    add(
        "exit_configuration",
        "Exit-point configuration",
        exit_configuration_points,
        f"{payload.exit_points} exit point(s) are declared for {payload.expected_attendees:,} attendees.",
    )

    add(
        "ingress",
        "Peak arrival pressure",
        entry_points,
        f"The assumed busiest 30-minute arrival window uses about {entry_utilization:.0f}% of stated aggregate entry throughput.",
    )

    if egress_minutes > 30:
        egress_points = 24
    elif egress_minutes > 20:
        egress_points = 16
    elif egress_minutes > 10:
        egress_points = 8
    else:
        egress_points = 0
    add(
        "egress",
        "Nominal exit throughput",
        egress_points,
        f"Attendance divided by stated aggregate exit throughput is {egress_minutes:.1f} minutes; this is not an evacuation-time prediction.",
    )

    if payload.on_site_staff == 0:
        staffing_points = 12
    else:
        ratio = payload.expected_attendees / payload.on_site_staff
        staffing_points = 10 if ratio > 250 else 7 if ratio > 150 else 4 if ratio > 100 else 0
    add(
        "staffing",
        "On-site staff coverage",
        staffing_points,
        (
            "No on-site staff have been entered."
            if payload.on_site_staff == 0
            else f"There is approximately one on-site staff member per {payload.expected_attendees / payload.on_site_staff:.0f} attendees."
        ),
    )

    trained_points = 0
    if payload.on_site_staff:
        trained_share = payload.trained_safety_staff / payload.on_site_staff
        trained_points = 5 if trained_share < 0.25 else 3 if trained_share < 0.5 else 0
        add(
            "trained_staff",
            "Trained safety staff share",
            trained_points,
            f"{trained_share:.0%} of the stated on-site team is identified as trained safety staff.",
        )

    add(
        "emergency_plan",
        "Emergency plan review",
        0 if payload.emergency_plan_reviewed else 10,
        "The emergency plan is marked as reviewed."
        if payload.emergency_plan_reviewed
        else "The emergency plan has not been marked as reviewed.",
    )

    pa_points = (
        8 if payload.public_address_coverage_pct < 60
        else 4 if payload.public_address_coverage_pct < 85
        else 0
    )
    add(
        "communications",
        "Public-address coverage",
        pa_points,
        f"Declared public-address coverage is {payload.public_address_coverage_pct:.0f}%.",
    )

    add(
        "first_aid",
        "First-aid provision",
        0 if payload.first_aid_team_present else 5,
        "A first-aid team is marked as present."
        if payload.first_aid_team_present
        else "No first-aid team is marked as present.",
    )

    add(
        "accessibility",
        "Accessibility arrangements",
        0 if payload.accessibility_plan_ready else (7 if payload.crowd_profile == "accessibility_needs" else 4),
        "Accessibility arrangements are marked as ready."
        if payload.accessibility_plan_ready
        else "Accessibility arrangements are not marked as ready.",
    )

    weather_points = {"none": 0, "moderate": 4, "severe": 10}[payload.weather_risk]
    add("weather", "Weather exposure", weather_points, f"Weather risk is recorded as {payload.weather_risk}.")
    add(
        "crowd_profile",
        "Crowd profile",
        5 if payload.crowd_profile == "high_energy"
        else 3 if payload.crowd_profile == "accessibility_needs"
        else 2 if payload.crowd_profile == "mixed_age"
        else 0,
        f"The selected crowd profile is {payload.crowd_profile.replace('_', ' ')}.",
    )
    add("alcohol", "Alcohol service", 4 if payload.alcohol_present else 0, "Alcohol service is marked as present.")
    add(
        "prior_incidents",
        "Previous crowd incidents",
        7 if payload.prior_crowd_incidents else 0,
        "Previous crowd incidents are recorded for this event or venue.",
    )
    add(
        "counterflow",
        "Counterflow movement",
        6 if payload.counterflow_expected else 0,
        "Conflicting or counterflow movement is expected.",
    )

    score = min(100, sum(item["points"] for item in factors))
    level = _risk_level(score)
    recommendations: list[str] = []

    if density_points >= 18:
        recommendations.append(
            "Review the attendance cap, usable-area calculation, barriers and circulation layout with the venue safety lead."
        )
    if entry_configuration_points:
        recommendations.append(
            "Validate entry-point distribution, queue storage and staffing so the declared access points do not create a single concentrated arrival stream."
        )
    if exit_configuration_points:
        recommendations.append(
            "Review the number, separation and independence of exits; verify that the stated throughput is achievable across all operating conditions."
        )
    if entry_points >= 8:
        recommendations.append(
            "Stagger arrivals, separate queue and through-movement space, and verify entry throughput under peak conditions."
        )
    if egress_points >= 8:
        recommendations.append(
            "Re-check exit availability, discharge assumptions, route obstructions and accessible egress with a competent assessor."
        )
    if staffing_points or trained_points:
        recommendations.append(
            "Validate steward deployment by zone and time, and brief staff on escalation, communications and stop-event authority."
        )
    if not payload.emergency_plan_reviewed:
        recommendations.append(
            "Review and exercise the emergency plan, including command roles, evacuation support and coordination with local responders."
        )
    if pa_points:
        recommendations.append(
            "Test public-address audibility in occupied conditions and provide a tested backup communication method."
        )
    if not payload.first_aid_team_present:
        recommendations.append("Confirm first-aid coverage, access routes and escalation arrangements before opening.")
    if not payload.accessibility_plan_ready:
        recommendations.append(
            "Complete an accessible-event review covering step-free routes, viewing areas, communication and assisted evacuation."
        )
    if payload.weather_risk != "none":
        recommendations.append("Set weather monitoring triggers and a documented pause, shelter or cancellation decision process.")
    if payload.alcohol_present:
        recommendations.append("Add proportionate welfare, safeguarding and intoxication-response arrangements to the event brief.")
    if payload.prior_crowd_incidents:
        recommendations.append("Review previous incident reports and verify that corrective actions are closed and effective.")
    if payload.counterflow_expected:
        recommendations.append("Separate opposing flows where practicable and use stewards at crossing and merge points.")
    if not recommendations:
        recommendations.append(
            "Maintain the documented staffing, communications and access arrangements; re-assess when attendance or conditions change."
        )
    if level in {"high", "critical"}:
        recommendations.insert(
            0,
            "Escalate this screening result to the event safety lead before doors open; do not rely on the score as an approval to proceed.",
        )

    return {
        "event_name": payload.event_name,
        "event_type": payload.event_type,
        "expected_attendees": payload.expected_attendees,
        "venue_area_m2": round(payload.venue_area_m2, 2),
        "density_persons_per_m2": round(density, 2),
        "entry_utilization_pct": round(entry_utilization, 1),
        "estimated_egress_minutes": round(egress_minutes, 1),
        "risk_score": score,
        "risk_level": level,
        "factors": factors,
        "recommendations": recommendations,
        "screening_notes": [
            "CRASE is a decision-support screening tool, not a statutory capacity calculator, evacuation simulation or safety certificate.",
            "Density, ingress and egress bands are transparent planning assumptions. Validate them against venue geometry, local rules and professional assessment.",
            "Nominal egress minutes are attendance divided by declared aggregate exit throughput; they do not model route travel, flow interactions, delays or accessibility needs.",
            "The peak-arrival estimate assumes the selected share of attendees arrives within 30 minutes. Replace this assumption with measured event data when available.",
            "A single declared entry or two-or-fewer declared exits for events above 2,000 attendees add configuration screening points; point counts alone do not establish statutory exit width or capacity.",
        ],
    }
