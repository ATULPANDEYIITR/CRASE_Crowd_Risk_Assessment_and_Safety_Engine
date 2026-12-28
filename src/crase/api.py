"""FastAPI application and HTTP endpoints."""

from __future__ import annotations

import csv
import io
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.crase import __version__
from src.crase.engine import evaluate_assessment
from src.crase.operations.api import create_operations_router
from src.crase.repository import AssessmentRepository
from src.crase.scenarios import compare_scenarios
from src.crase.schemas import (
    AnalyticsOverview,
    AssessmentList,
    AssessmentRequest,
    AssessmentResult,
    AuditTrailResponse,
    HealthResponse,
    ScenarioComparison,
    ScenarioRequest,
)

STATIC_DIR = Path(__file__).parent / "static"


def _spreadsheet_safe(value: object) -> str:
    """Prevent CSV formula execution when text is opened in spreadsheet software."""

    text = str(value)
    formula_candidate = text.lstrip(" \t\r\n")
    if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) or formula_candidate.startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + text
    return text


def create_app(repository: AssessmentRepository | None = None) -> FastAPI:
    """Create an app instance; dependency injection keeps tests isolated."""

    database_path = os.getenv("CRASE_DATABASE_PATH", "data/crase.sqlite3")
    store = repository or AssessmentRepository(database_path)
    store.initialize()

    application = FastAPI(
        title="CRASE | Crowd Risk Assessment and Safety Engine",
        description=(
            "Explainable crowd-risk screening, bounded what-if analysis, "
            "assessment history and a tamper-evident audit chain."
        ),
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    application.state.repository = store
    application.include_router(create_operations_router(store.database_path))

    allowed_hosts = [
        host.strip()
        for host in os.getenv("CRASE_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    ]
    if allowed_hosts:
        application.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        )
        return response

    def get_repository(request: Request) -> AssessmentRepository:
        return request.app.state.repository

    @application.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(version=__version__)

    @application.post(
        "/api/v1/assessments",
        response_model=AssessmentResult,
        status_code=status.HTTP_201_CREATED,
        tags=["assessments"],
    )
    def create_assessment(
        payload: AssessmentRequest,
        store: AssessmentRepository = Depends(get_repository),
    ) -> AssessmentResult:
        evaluated = evaluate_assessment(payload)
        assessment = AssessmentResult(
            id=str(uuid4()),
            created_at=datetime.now(UTC),
            inputs=payload,
            **evaluated,
        )
        return store.save(assessment)

    @application.get(
        "/api/v1/assessments", response_model=AssessmentList, tags=["assessments"]
    )
    def list_assessments(
        limit: int = Query(default=20, ge=1, le=100),
        store: AssessmentRepository = Depends(get_repository),
    ) -> AssessmentList:
        items, total = store.list(limit=limit)
        return AssessmentList(items=items, total=total)

    @application.get(
        "/api/v1/exports/assessments.csv",
        tags=["exports"],
        responses={200: {"content": {"text/csv": {}}}},
    )
    def export_assessments(
        limit: int = Query(default=1000, ge=1, le=5000),
        store: AssessmentRepository = Depends(get_repository),
    ) -> Response:
        """Download a bounded CSV export with spreadsheet-formula protection."""

        items, total = store.list(limit=limit)
        buffer = io.StringIO(newline="")
        output = csv.writer(buffer)
        output.writerow(
            [
                "assessment_id",
                "created_at_utc",
                "event_name",
                "event_type",
                "expected_attendees",
                "venue_area_m2",
                "density_persons_per_m2",
                "entry_utilization_pct",
                "nominal_egress_minutes",
                "risk_score",
                "risk_level",
                "recommendations",
            ]
        )
        for item in items:
            output.writerow(
                [
                    item.id,
                    item.created_at.isoformat(),
                    _spreadsheet_safe(item.event_name),
                    item.event_type,
                    item.expected_attendees,
                    item.venue_area_m2,
                    item.density_persons_per_m2,
                    item.entry_utilization_pct,
                    item.estimated_egress_minutes,
                    item.risk_score,
                    item.risk_level,
                    _spreadsheet_safe(" | ".join(item.recommendations)),
                ]
            )
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="crase-assessments.csv"',
                "X-Exported-Records": str(len(items)),
                "X-Total-Records": str(total),
            },
        )

    @application.get(
        "/api/v1/analytics/overview",
        response_model=AnalyticsOverview,
        tags=["analytics"],
    )
    def analytics_overview(
        days: int = Query(default=30, ge=7, le=365),
        store: AssessmentRepository = Depends(get_repository),
    ) -> AnalyticsOverview:
        """Summarize persisted assessments over a bounded UTC date window."""

        return AnalyticsOverview.model_validate(store.analytics(days=days))

    @application.get(
        "/api/v1/audit",
        response_model=AuditTrailResponse,
        tags=["audit"],
    )
    def audit_trail(
        limit: int = Query(default=50, ge=1, le=500),
        store: AssessmentRepository = Depends(get_repository),
    ) -> AuditTrailResponse:
        events, total, head_hash, verified = store.audit(limit=limit)
        return AuditTrailResponse(
            verified=verified,
            total_events=total,
            head_hash=head_hash,
            events=events,
        )

    @application.post(
        "/api/v1/scenarios/compare",
        response_model=ScenarioComparison,
        tags=["scenario analysis"],
    )
    def compare(
        payload: ScenarioRequest,
    ) -> ScenarioComparison:
        try:
            return compare_scenarios(payload)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @application.get(
        "/api/v1/assessments/{assessment_id}",
        response_model=AssessmentResult,
        tags=["assessments"],
    )
    def get_assessment(
        assessment_id: str,
        store: AssessmentRepository = Depends(get_repository),
    ) -> AssessmentResult:
        assessment = store.get(assessment_id)
        if assessment is None:
            raise HTTPException(status_code=404, detail="Assessment not found")
        return assessment

    @application.delete(
        "/api/v1/assessments/{assessment_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["assessments"],
    )
    def delete_assessment(
        assessment_id: str,
        store: AssessmentRepository = Depends(get_repository),
    ) -> Response:
        if not store.delete(assessment_id):
            raise HTTPException(status_code=404, detail="Assessment not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return application


app = create_app()
