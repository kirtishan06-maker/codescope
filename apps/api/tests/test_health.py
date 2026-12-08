"""Tests for health endpoint, typed settings, and CORS defaults."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from codescope_api.core.config import Settings
from codescope_api.main import create_app


def test_health_endpoint_returns_structured_status() -> None:
    """GET /api/v1/health returns structured service metadata and UTC timestamp."""
    settings = Settings(_env_file=None, codescope_env="test", app_version="0.1.0")
    client = TestClient(create_app(settings=settings))

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "codescope-api"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "test"

    parsed_ts = datetime.fromisoformat(payload["timestamp"])
    assert parsed_ts.tzinfo is not None


def test_cors_allows_configured_origin_and_blocks_disallowed_origin() -> None:
    """CORS headers apply only to configured origins and disable credentials by default."""
    settings = Settings(
        _env_file=None,
        cors_origins=["http://localhost:3000"],
        cors_allow_credentials=False,
    )
    client = TestClient(create_app(settings=settings))

    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-credentials" not in allowed.headers

    disallowed = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert disallowed.status_code == 200
    assert "access-control-allow-origin" not in disallowed.headers


def test_settings_parse_comma_separated_cors_origins() -> None:
    """Comma-separated CORS_ORIGINS values parse into a clean list of origins."""
    settings = Settings(
        _env_file=None,
        cors_origins="http://localhost:3000, http://127.0.0.1:3000",  # type: ignore[arg-type]
    )
    assert settings.cors_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]


def test_settings_reject_wildcard_cors_with_credentials() -> None:
    """Wildcard '*' CORS origins must never be combined with allow_credentials=True."""
    with pytest.raises(ValidationError, match="Wildcard CORS origin"):
        Settings(
            _env_file=None,
            cors_origins=["*"],
            cors_allow_credentials=True,
        )
