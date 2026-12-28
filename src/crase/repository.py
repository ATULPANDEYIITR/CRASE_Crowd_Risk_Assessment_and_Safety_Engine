"""SQLite persistence with a tamper-evident, hash-linked audit trail."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from src.crase.schemas import AssessmentResult

GENESIS_HASH = "0" * 64


def _canonical_json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _event_hash(previous_hash: str, payload: dict[str, Any]) -> str:
    message = previous_hash + _canonical_json(payload)
    return hashlib.sha256(message.encode("utf-8")).hexdigest()


class AssessmentRepository:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            expanded_path = Path(self.database_path).expanduser()
            expanded_path.parent.mkdir(parents=True, exist_ok=True)
            self.database_path = str(expanded_path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS assessments (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    risk_score INTEGER NOT NULL,
                    risk_level TEXT NOT NULL,
                    payload TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_assessments_created_at ON assessments(created_at DESC)"
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    action TEXT NOT NULL,
                    assessment_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_events(created_at DESC)"
            )

    @staticmethod
    def _append_audit_event(
        connection: sqlite3.Connection,
        action: str,
        assessment: AssessmentResult,
    ) -> None:
        previous = connection.execute(
            "SELECT event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else GENESIS_HASH
        created_at = datetime.now(UTC).isoformat()
        payload: dict[str, Any] = {
            "action": action,
            "assessment_id": assessment.id,
            "event_name": assessment.event_name,
            "risk_level": assessment.risk_level,
            "risk_score": assessment.risk_score,
            "occurred_at": created_at,
        }
        digest = _event_hash(previous_hash, payload)
        connection.execute(
            """INSERT INTO audit_events
               (created_at, action, assessment_id, payload, previous_hash, event_hash)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (created_at, action, assessment.id, _canonical_json(payload), previous_hash, digest),
        )

    def save(self, assessment: AssessmentResult) -> AssessmentResult:
        payload = assessment.model_dump_json()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO assessments (id, created_at, risk_score, risk_level, payload) VALUES (?, ?, ?, ?, ?)",
                (
                    assessment.id,
                    assessment.created_at.isoformat(),
                    assessment.risk_score,
                    assessment.risk_level,
                    payload,
                ),
            )
            self._append_audit_event(connection, "assessment.created", assessment)
        return assessment

    def get(self, assessment_id: str) -> AssessmentResult | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM assessments WHERE id = ?", (assessment_id,)
            ).fetchone()
        return AssessmentResult.model_validate_json(row["payload"]) if row else None

    def list(self, limit: int = 20) -> tuple[list[AssessmentResult], int]:
        with self._connection() as connection:
            total = connection.execute("SELECT COUNT(*) FROM assessments").fetchone()[0]
            rows = connection.execute(
                "SELECT payload FROM assessments ORDER BY created_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [AssessmentResult.model_validate_json(row["payload"]) for row in rows], total

    def delete(self, assessment_id: str) -> bool:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT payload FROM assessments WHERE id = ?", (assessment_id,)
            ).fetchone()
            if row is None:
                return False
            assessment = AssessmentResult.model_validate_json(row["payload"])
            self._append_audit_event(connection, "assessment.deleted", assessment)
            connection.execute("DELETE FROM assessments WHERE id = ?", (assessment_id,))
            return True

    def audit(self, limit: int = 100) -> tuple[list[dict[str, Any]], int, str, bool]:
        """Verify the full hash chain and return the newest events first."""

        with self._connection() as connection:
            rows = connection.execute(
                """SELECT sequence, created_at, action, assessment_id, payload,
                          previous_hash, event_hash
                   FROM audit_events ORDER BY sequence ASC"""
            ).fetchall()

        expected_previous = GENESIS_HASH
        verified = True
        events: list[dict[str, Any]] = []
        for row in rows:
            try:
                payload = json.loads(row["payload"])
                if not isinstance(payload, dict):
                    raise ValueError("Audit payload is not a JSON object.")
            except (json.JSONDecodeError, ValueError):
                payload = {"_invalid_payload": True}
                verified = False

            calculated_hash = _event_hash(expected_previous, payload)
            if (
                row["previous_hash"] != expected_previous
                or row["event_hash"] != calculated_hash
                or row["action"] != payload.get("action")
                or row["assessment_id"] != payload.get("assessment_id")
                or row["created_at"] != payload.get("occurred_at")
            ):
                verified = False
            expected_previous = row["event_hash"]
            events.append(
                {
                    "sequence": row["sequence"],
                    "created_at": row["created_at"],
                    "action": row["action"],
                    "assessment_id": row["assessment_id"],
                    "payload": payload,
                    "previous_hash": row["previous_hash"],
                    "event_hash": row["event_hash"],
                }
            )

        return list(reversed(events[-limit:])), len(rows), expected_previous, verified


    def analytics(self, days: int = 30) -> dict[str, Any]:
        """Aggregate persisted assessments into a bounded UTC reporting window."""

        if not 1 <= days <= 365:
            raise ValueError("days must be between 1 and 365")

        end_date = datetime.now(UTC).date()
        start_date = end_date - timedelta(days=days - 1)
        window_start = f"{start_date.isoformat()}T00:00:00+00:00"
        window_end = f"{(end_date + timedelta(days=1)).isoformat()}T00:00:00+00:00"

        with self._connection() as connection:
            totals = connection.execute(
                """SELECT COUNT(*) AS total,
                          AVG(risk_score) AS average_score,
                          SUM(CASE WHEN risk_level IN ('high', 'critical')
                                   THEN 1 ELSE 0 END) AS high_critical
                   FROM assessments
                   WHERE created_at >= ? AND created_at < ?""",
                (window_start, window_end),
            ).fetchone()
            distribution_rows = connection.execute(
                """SELECT risk_level, COUNT(*) AS total
                   FROM assessments
                   WHERE created_at >= ? AND created_at < ?
                   GROUP BY risk_level""",
                (window_start, window_end),
            ).fetchall()
            daily_rows = connection.execute(
                """SELECT substr(created_at, 1, 10) AS day,
                          COUNT(*) AS total,
                          AVG(risk_score) AS average_score,
                          SUM(CASE WHEN risk_level IN ('high', 'critical')
                                   THEN 1 ELSE 0 END) AS high_critical
                   FROM assessments
                   WHERE created_at >= ? AND created_at < ?
                   GROUP BY substr(created_at, 1, 10)
                   ORDER BY day ASC""",
                (window_start, window_end),
            ).fetchall()

        distribution = {
            "low": 0,
            "guarded": 0,
            "high": 0,
            "critical": 0,
        }
        distribution.update(
            {row["risk_level"]: row["total"] for row in distribution_rows}
        )
        daily_by_date = {row["day"]: row for row in daily_rows}
        daily_trend = []
        for offset in range(days):
            day = (start_date + timedelta(days=offset)).isoformat()
            row = daily_by_date.get(day)
            daily_trend.append(
                {
                    "day": day,
                    "total": row["total"] if row else 0,
                    "average_risk_score": (
                        round(float(row["average_score"]), 1)
                        if row and row["average_score"] is not None
                        else None
                    ),
                    "high_critical": row["high_critical"] if row else 0,
                }
            )

        return {
            "window_days": days,
            "start_date": start_date,
            "end_date": end_date,
            "total_assessments": totals["total"],
            "average_risk_score": (
                round(float(totals["average_score"]), 1)
                if totals["average_score"] is not None
                else None
            ),
            "high_critical_count": totals["high_critical"] or 0,
            "risk_distribution": distribution,
            "daily_trend": daily_trend,
        }
