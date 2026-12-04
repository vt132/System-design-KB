"""Tests for the server walking skeleton (skipped when the [server] extra is not installed)."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from kbcore import __version__
from kbserver.app import create_app


def test_healthz() -> None:
    response = TestClient(create_app()).get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_version_defaults_to_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KB_BUILD_ID", raising=False)
    response = TestClient(create_app()).get("/version")
    assert response.json() == {"version": __version__, "build_id": "dev"}


def test_version_reports_build_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KB_BUILD_ID", "abc123")
    response = TestClient(create_app()).get("/version")
    assert response.json()["build_id"] == "abc123"
