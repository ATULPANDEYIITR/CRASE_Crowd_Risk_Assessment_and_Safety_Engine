"""Shared isolated API fixtures."""

import pytest
from fastapi.testclient import TestClient

from src.crase.api import create_app
from src.crase.repository import AssessmentRepository


@pytest.fixture()
def client(tmp_path):
    repository = AssessmentRepository(tmp_path / "crase-test.sqlite3")
    app = create_app(repository)
    with TestClient(app) as test_client:
        yield test_client
