"""HTTP routes for operational action management."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, status

from src.crase.operations.repository import (
    ActionAssessmentNotFoundError,
    ActionConflictError,
    ActionNotFoundError,
    ActionTransitionError,
    OperationsRepository,
)
from src.crase.operations.schemas import (
    ActionAuditResponse,
    ActionCollection,
    ActionCreate,
    ActionPriority,
    ActionRecord,
    ActionStatus,
    ActionSummary,
    ActionUpdate,
)


def create_operations_router(database_path: str | Path) -> APIRouter:
    """Create the operations router against the application's SQLite database."""

    repository = OperationsRepository(database_path)
    repository.initialize()
    router = APIRouter(prefix="/api/v1", tags=["operations"])

    @router.post(
        "/actions",
        response_model=ActionRecord,
        status_code=status.HTTP_201_CREATED,
    )
    def create_action(payload: ActionCreate) -> ActionRecord:
        try:
            return repository.create(payload)
        except ActionAssessmentNotFoundError as error:
            raise HTTPException(status_code=404, detail="Linked assessment not found.") from error
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @router.get("/actions", response_model=ActionCollection)
    def list_actions(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=50_000),
        status_filter: ActionStatus | None = Query(default=None, alias="status"),
        priority: ActionPriority | None = None,
        assessment_id: str | None = Query(default=None, min_length=1, max_length=80),
        event_name: str | None = Query(default=None, min_length=1, max_length=120),
    ) -> ActionCollection:
        items, total = repository.list(
            limit=limit,
            offset=offset,
            status_filter=status_filter,
            priority=priority,
            assessment_id=assessment_id,
            event_name=event_name,
        )
        return ActionCollection(items=items, total=total, limit=limit, offset=offset)

    @router.get("/actions/{action_id}", response_model=ActionRecord)
    def get_action(action_id: str) -> ActionRecord:
        action = repository.get(action_id)
        if action is None:
            raise HTTPException(status_code=404, detail="Action not found.")
        return action

    @router.patch("/actions/{action_id}", response_model=ActionRecord)
    def update_action(action_id: str, payload: ActionUpdate) -> ActionRecord:
        try:
            return repository.update(action_id, payload)
        except ActionNotFoundError as error:
            raise HTTPException(status_code=404, detail="Action not found.") from error
        except (ActionConflictError, ActionTransitionError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @router.get("/operations/summary", response_model=ActionSummary)
    def operations_summary() -> ActionSummary:
        return repository.summary()

    @router.get("/operations/audit", response_model=ActionAuditResponse)
    def operations_audit(
        limit: int = Query(default=50, ge=1, le=500),
    ) -> ActionAuditResponse:
        return repository.audit(limit=limit)

    return router
