"""Small SQLite repository for persistent assessment history."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from src.crase.schemas import AssessmentResult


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
                "SELECT payload FROM assessments ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [AssessmentResult.model_validate_json(row["payload"]) for row in rows], total

    def delete(self, assessment_id: str) -> bool:
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM assessments WHERE id = ?", (assessment_id,))
            return cursor.rowcount > 0
