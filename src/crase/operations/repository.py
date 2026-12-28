"""SQLite persistence and hash-linked history for operational actions."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.crase.operations.schemas import (
    ActionAuditEvent,
    ActionAuditResponse,
    ActionCreate,
    ActionRecord,
    ActionStatus,
    ActionSummary,
    ActionUpdate,
)

GENESIS_HASH = "0" * 64
ACTIVE_STATUSES = ("open", "in_progress", "blocked")
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "open": {"in_progress", "blocked", "cancelled"},
    "in_progress": {"blocked", "closed", "cancelled"},
    "blocked": {"in_progress", "cancelled"},
    "closed": set(),
    "cancelled": set(),
}


class ActionNotFoundError(Exception):
    """Raised when an action identifier does not exist."""


class ActionAssessmentNotFoundError(Exception):
    """Raised when an action references an absent assessment."""


class ActionConflictError(Exception):
    """Raised when an update is based on a stale action version."""


class ActionTransitionError(Exception):
    """Raised when an action workflow transition is not permitted."""


def _canonical_json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _event_hash(previous_hash: str, payload: dict[str, Any]) -> str:
    return hashlib.sha256((previous_hash + _canonical_json(payload)).encode("utf-8")).hexdigest()


class OperationsRepository:
    """Persist actions, enforce optimistic concurrency and verify change history."""

    def __init__(self, database_path: str | Path) -> None:
        raw_path = str(database_path)
        if raw_path == ":memory:":
            self.database_path = raw_path
        else:
            path = Path(raw_path).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            self.database_path = str(path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS operational_actions (
                    id TEXT PRIMARY KEY,
                    assessment_id TEXT REFERENCES assessments(id) ON DELETE SET NULL,
                    event_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    owner_role TEXT NOT NULL CHECK (
                        owner_role IN (
                            'event_director', 'operations_manager', 'safety_lead',
                            'steward_lead', 'security_lead', 'medical_lead', 'venue_manager'
                        )
                    ),
                    priority TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'critical')),
                    status TEXT NOT NULL CHECK (
                        status IN ('open', 'in_progress', 'blocked', 'closed', 'cancelled')
                    ),
                    due_date TEXT,
                    resolution_note TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1)
                )"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS idx_actions_status_priority_due
                   ON operational_actions(status, priority, due_date)"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS idx_actions_assessment_created
                   ON operational_actions(assessment_id, created_at DESC)"""
            )
            connection.execute(
                """CREATE INDEX IF NOT EXISTS idx_actions_event_created
                   ON operational_actions(event_name, created_at DESC)"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS operations_audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    action_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_operations_audit_action "
                "ON operations_audit_events(action_id, sequence DESC)"
            )

    @staticmethod
    def _append_audit_event(connection: sqlite3.Connection, row: sqlite3.Row, action: str) -> None:
        previous = connection.execute(
            "SELECT event_hash FROM operations_audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else GENESIS_HASH
        occurred_at = row["updated_at"]
        payload: dict[str, Any] = {
            "action_id": row["id"],
            "action": action,
            "event_name": row["event_name"],
            "status": row["status"],
            "priority": row["priority"],
            "version": row["version"],
            "occurred_at": occurred_at,
        }
        digest = _event_hash(previous_hash, payload)
        connection.execute(
            """INSERT INTO operations_audit_events
               (action_id, action, occurred_at, payload, previous_hash, event_hash)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                row["id"],
                action,
                occurred_at,
                _canonical_json(payload),
                previous_hash,
                digest,
            ),
        )

    @staticmethod
    def _record(row: sqlite3.Row) -> ActionRecord:
        return ActionRecord.model_validate(dict(row))

    def create(self, payload: ActionCreate) -> ActionRecord:
        action_id = str(uuid4())
        now = datetime.now(UTC).isoformat()
        due_date = payload.due_date.isoformat() if payload.due_date else None

        with self._connection() as connection:
            if payload.assessment_id:
                assessment = connection.execute(
                    "SELECT payload FROM assessments WHERE id = ?",
                    (payload.assessment_id,),
                ).fetchone()
                if assessment is None:
                    raise ActionAssessmentNotFoundError(payload.assessment_id)
                assessment_payload = json.loads(assessment["payload"])
                assessed_event = str(assessment_payload.get("event_name", ""))
                if assessed_event.casefold() != payload.event_name.casefold():
                    raise ValueError(
                        "event_name must match the event_name of the linked assessment."
                    )

            connection.execute(
                """INSERT INTO operational_actions
                   (id, assessment_id, event_name, title, description, owner_role, priority,
                    status, due_date, resolution_note, created_at, updated_at, version)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, NULL, ?, ?, 1)""",
                (
                    action_id,
                    payload.assessment_id,
                    payload.event_name,
                    payload.title,
                    payload.description,
                    payload.owner_role,
                    payload.priority,
                    due_date,
                    now,
                    now,
                ),
            )
            row = connection.execute(
                "SELECT * FROM operational_actions WHERE id = ?", (action_id,)
            ).fetchone()
            self._append_audit_event(connection, row, "action.created")

        return self.get(action_id)  # type: ignore[return-value]

    def get(self, action_id: str) -> ActionRecord | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM operational_actions WHERE id = ?", (action_id,)
            ).fetchone()
        return self._record(row) if row else None

    def list(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        status_filter: ActionStatus | None = None,
        priority: str | None = None,
        assessment_id: str | None = None,
        event_name: str | None = None,
    ) -> tuple[list[ActionRecord], int]:
        clauses: list[str] = []
        parameters: list[object] = []
        if status_filter is not None:
            clauses.append("status = ?")
            parameters.append(status_filter)
        if priority is not None:
            clauses.append("priority = ?")
            parameters.append(priority)
        if assessment_id is not None:
            clauses.append("assessment_id = ?")
            parameters.append(assessment_id)
        if event_name is not None:
            clauses.append("event_name LIKE ? COLLATE NOCASE")
            parameters.append(f"%{event_name}%")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self._connection() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) FROM operational_actions {where}", parameters
            ).fetchone()[0]
            rows = connection.execute(
                f"""SELECT * FROM operational_actions {where}
                    ORDER BY CASE priority
                        WHEN 'critical' THEN 0 WHEN 'high' THEN 1
                        WHEN 'medium' THEN 2 ELSE 3 END,
                    CASE WHEN due_date IS NULL THEN 1 ELSE 0 END,
                    due_date ASC, created_at DESC
                    LIMIT ? OFFSET ?""",
                [*parameters, limit, offset],
            ).fetchall()
        return [self._record(row) for row in rows], total

    def update(self, action_id: str, payload: ActionUpdate) -> ActionRecord:
        updates = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
        now = datetime.now(UTC).isoformat()

        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT * FROM operational_actions WHERE id = ?", (action_id,)
            ).fetchone()
            if current is None:
                raise ActionNotFoundError(action_id)
            if current["version"] != payload.expected_version:
                raise ActionConflictError(
                    f"Action version is {current['version']}; reload it before updating."
                )
            if current["status"] in {"closed", "cancelled"}:
                raise ActionTransitionError("Closed or cancelled actions are terminal.")

            new_status = updates.get("status", current["status"])
            if new_status != current["status"] and new_status not in ALLOWED_TRANSITIONS[
                current["status"]
            ]:
                raise ActionTransitionError(
                    f"Transition from {current['status']} to {new_status} is not allowed."
                )

            if new_status == "closed":
                resolution = updates.get("resolution_note", current["resolution_note"])
                if not resolution or len(str(resolution).strip()) < 10:
                    raise ActionTransitionError(
                        "Closing an action requires a resolution_note of at least 10 characters."
                    )

            allowed_fields = {
                "status",
                "priority",
                "owner_role",
                "due_date",
                "resolution_note",
            }
            assignments: list[str] = []
            values: list[object] = []
            for field_name, value in updates.items():
                if field_name not in allowed_fields:
                    continue
                if field_name == "due_date":
                    value = value.isoformat() if value is not None else None
                assignments.append(f"{field_name} = ?")
                values.append(value)
            assignments.extend(["updated_at = ?", "version = version + 1"])
            values.extend([now, action_id, payload.expected_version])

            result = connection.execute(
                f"""UPDATE operational_actions
                    SET {", ".join(assignments)}
                    WHERE id = ? AND version = ?""",
                values,
            )
            if result.rowcount != 1:
                raise ActionConflictError("The action changed during this update.")

            updated = connection.execute(
                "SELECT * FROM operational_actions WHERE id = ?", (action_id,)
            ).fetchone()
            self._append_audit_event(connection, updated, "action.updated")

        record = self.get(action_id)
        if record is None:
            raise ActionNotFoundError(action_id)
        return record

    def summary(self) -> ActionSummary:
        today = datetime.now(UTC).date().isoformat()
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT status, COUNT(*) AS count FROM operational_actions GROUP BY status"
            ).fetchall()
            overdue = connection.execute(
                """SELECT COUNT(*) FROM operational_actions
                   WHERE status IN ('open', 'in_progress', 'blocked')
                     AND due_date IS NOT NULL AND due_date < ?""",
                (today,),
            ).fetchone()[0]
            urgent = connection.execute(
                """SELECT COUNT(*) FROM operational_actions
                   WHERE status IN ('open', 'in_progress', 'blocked')
                     AND priority IN ('high', 'critical')"""
            ).fetchone()[0]

        counts = {
            "open": 0,
            "in_progress": 0,
            "blocked": 0,
            "closed": 0,
            "cancelled": 0,
        }
        counts.update({row["status"]: row["count"] for row in rows})
        return ActionSummary(
            total=sum(counts.values()),
            by_status=counts,
            overdue_open=overdue,
            urgent_open=urgent,
        )

    def audit(self, limit: int = 50) -> ActionAuditResponse:
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT sequence, action_id, action, occurred_at, payload,
                          previous_hash, event_hash
                   FROM operations_audit_events ORDER BY sequence ASC"""
            ).fetchall()

        previous_hash = GENESIS_HASH
        verified = True
        events: list[ActionAuditEvent] = []
        for row in rows:
            try:
                payload = json.loads(row["payload"])
                if not isinstance(payload, dict):
                    raise ValueError("Audit payload must be an object.")
            except (json.JSONDecodeError, ValueError):
                payload = {"invalid_payload": True}
                verified = False

            calculated = _event_hash(previous_hash, payload)
            if (
                row["previous_hash"] != previous_hash
                or row["event_hash"] != calculated
                or row["action_id"] != payload.get("action_id")
                or row["action"] != payload.get("action")
                or row["occurred_at"] != payload.get("occurred_at")
            ):
                verified = False
            try:
                events.append(
                    ActionAuditEvent(
                        sequence=row["sequence"],
                        action_id=row["action_id"],
                        action=row["action"],
                        occurred_at=row["occurred_at"],
                        payload=payload,
                        previous_hash=row["previous_hash"],
                        event_hash=row["event_hash"],
                    )
                )
            except ValueError:
                verified = False
            previous_hash = row["event_hash"]

        return ActionAuditResponse(
            verified=verified,
            total_events=len(rows),
            head_hash=previous_hash,
            events=list(reversed(events[-limit:])),
        )
