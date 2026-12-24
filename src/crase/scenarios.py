"""Scenario stress-testing service for CRASE."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from src.crase.engine import evaluate_assessment
from src.crase.schemas import (
    AssessmentRequest,
    ScenarioComparison,
    ScenarioRequest,
    ScenarioResult,
)


SCREENING_NOTE = (
    "Scenarios are deterministic what-if calculations based only on the supplied baseline "
    "and multipliers. They are not forecasts, probability estimates or evacuation simulations."
)


def _result(name: str, values: dict[str, Any], baseline_score: int) -> ScenarioResult:
    return ScenarioResult(
        name=name,
        risk_score=values["risk_score"],
        risk_level=values["risk_level"],
        delta_from_baseline=values["risk_score"] - baseline_score,
        density_persons_per_m2=values["density_persons_per_m2"],
        entry_utilization_pct=values["entry_utilization_pct"],
        estimated_egress_minutes=values["estimated_egress_minutes"],
        factors=values["factors"],
        recommendations=values["recommendations"],
    )


def compare_scenarios(request: ScenarioRequest) -> ScenarioComparison:
    """Calculate baseline and up to eight validated operational stress cases."""

    baseline_values = evaluate_assessment(request.baseline)
    baseline_score = baseline_values["risk_score"]
    baseline = _result("Baseline", baseline_values, baseline_score)
    results: list[ScenarioResult] = []

    for scenario in request.scenarios:
        source = request.baseline.model_dump()
        source["expected_attendees"] = round(
            request.baseline.expected_attendees * scenario.attendance_multiplier
        )
        source["venue_area_m2"] = (
            request.baseline.venue_area_m2 * scenario.area_multiplier
        )
        source["entry_capacity_persons_per_minute"] = (
            request.baseline.entry_capacity_persons_per_minute
            * scenario.entry_capacity_multiplier
        )
        source["exit_capacity_persons_per_minute"] = (
            request.baseline.exit_capacity_persons_per_minute
            * scenario.exit_capacity_multiplier
        )
        new_staff = round(request.baseline.on_site_staff * scenario.staff_multiplier)
        source["on_site_staff"] = new_staff
        if request.baseline.on_site_staff:
            trained_share = (
                request.baseline.trained_safety_staff / request.baseline.on_site_staff
            )
            source["trained_safety_staff"] = min(new_staff, round(new_staff * trained_share))
        else:
            source["trained_safety_staff"] = 0
        if scenario.weather_risk is not None:
            source["weather_risk"] = scenario.weather_risk
        if scenario.counterflow_expected is not None:
            source["counterflow_expected"] = scenario.counterflow_expected

        try:
            adjusted = AssessmentRequest.model_validate(source)
        except ValidationError as error:
            raise ValueError(
                f"Scenario '{scenario.name}' produces inputs outside CRASE's validated range: "
                f"{error.errors(include_url=False)}"
            ) from error

        values = evaluate_assessment(adjusted)
        results.append(_result(scenario.name, values, baseline_score))

    return ScenarioComparison(
        baseline=baseline,
        scenarios=results,
        screening_note=SCREENING_NOTE,
    )
