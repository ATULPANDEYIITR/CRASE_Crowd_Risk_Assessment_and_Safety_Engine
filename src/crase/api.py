"""FastAPI application and HTTP endpoints."""

from __future__ import annotations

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
from src.crase.repository import AssessmentRepository
from src.crase.schemas import (
    AssessmentList,
    AssessmentRequest,
    AssessmentResult,
    HealthResponse,
)

STATIC_DIR = Path(__file__).parent / "static"


def create_app(repository: AssessmentRepository | None = None) -> FastAPI:
    """Create an app instance; dependency injection keeps tests isolated."""

    database_path = os.getenv("CRASE_DATABASE_PATH", "data/crase.sqlite3")
    store = repository or AssessmentRepository(database_path)
    store.initialize()

    application = FastAPI(
        title="CRASE | Crowd Risk Assessment and Safety Engine",
        description="Explainable crowd-risk screening and assessment history.",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    application.state.repository = store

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
