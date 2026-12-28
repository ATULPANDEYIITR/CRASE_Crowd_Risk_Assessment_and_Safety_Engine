"""Validated contracts for operational corrective actions."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ActionStatus = Literal["open", "in_progress", "blocked", "closed", "cancelled"]
ActionPriority = Literal["low", "medium", "high", "critical"]
ActionOwnerRole = Literal[
    "event_director",
    "operations_manager",
    "safety_lead",
    "steward_lead",
    "security_lead",
    "medical_lead",
    "venue_manager",
]


class ActionCreate(BaseModel):
    """An operational action linked to an event and, optionally, an assessment."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    assessment_id: str | None = Field(default=None, min_length=1, max_length=80)
    event_name: str = Field(min_length=3, max_length=120)
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(default="", max_length=2_000)
    owner_role: ActionOwnerRole
    priority: ActionPriority = "medium"
    due_date: date | None = None


class ActionUpdate(BaseModel):
    """A version-checked update to an action's ownership or workflow state."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    expected_version: int = Field(ge=1)
    status: ActionStatus | None = None
    priority: ActionPriority | None = None
    owner_role: ActionOwnerRole | None = None
    due_date: date | None = None
    resolution_note: str | None = Field(default=None, max_length=2_000)

    @model_validator(mode="after")
    def validate_update_fields(self) -> ActionUpdate:
        changed_fields = self.model_fields_set - {"expected_version"}
        if not changed_fields:
            raise ValueError("At least one action field must be supplied.")
        for field_name in ("status", "priority", "owner_role"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class ActionRecord(BaseModel):
    """Persisted action record returned by the operational API."""

    id: str
    assessment_id: str | None
    event_name: str
    title: str
    description: str
    owner_role: ActionOwnerRole
    priority: ActionPriority
    status: ActionStatus
    due_date: date | None
    resolution_note: str | None
    created_at: datetime
    updated_at: datetime
    version: int = Field(ge=1)


class ActionCollection(BaseModel):
    items: list[ActionRecord]
    total: int
    limit: int
    offset: int


class ActionSummary(BaseModel):
    total: int
    by_status: dict[str, int]
    overdue_open: int
    urgent_open: int


class ActionAuditEvent(BaseModel):
    sequence: int
    action_id: str
    action: Literal["action.created", "action.updated"]
    occurred_at: datetime
    payload: dict[str, object]
    previous_hash: str
    event_hash: str


class ActionAuditResponse(BaseModel):
    verified: bool
    total_events: int
    head_hash: str
    events: list[ActionAuditEvent]
