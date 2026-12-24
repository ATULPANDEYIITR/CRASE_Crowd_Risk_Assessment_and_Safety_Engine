"""Application entry-point contract."""

from main import app


def test_main_exports_fastapi_application() -> None:
    assert app.title == "CRASE | Crowd Risk Assessment and Safety Engine"
    assert app.version == "1.0.0"
