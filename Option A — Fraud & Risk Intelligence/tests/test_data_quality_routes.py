
import base64
import json
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.data_quality import router
from app.core import auth
from app.core.config import settings
from app.database.connection import get_db


GENERATED_AT = datetime(
    2026, 10, 31, 17, 0, tzinfo=timezone.utc
)


def create_authenticated_session_cookie(username: str) -> str:
    """Create a signed session cookie for an authenticated analyst."""

    session_data = {
        "analyst_username": username,
        "csrf_token": "test-csrf-token",
    }
    encoded_session = base64.b64encode(
        json.dumps(session_data).encode("utf-8")
    )
    signer = TimestampSigner(settings.SECRET_KEY)
    return signer.sign(encoded_session).decode("utf-8")


@pytest.fixture
def client(monkeypatch):
    """Create a test client with database and analyst session dependencies."""

    monkeypatch.setattr(auth.settings, "ANALYST_USERNAME", "test_analyst")

    assert settings.SECRET_KEY, "Session secret key is not configured."

    test_app = FastAPI()
    test_app.add_middleware(
        SessionMiddleware,
        secret_key=settings.SECRET_KEY,
        session_cookie=settings.SESSION_COOKIE_NAME,
        max_age=settings.SESSION_MAX_AGE_SECONDS,
        same_site="lax",
        https_only=settings.SESSION_COOKIE_SECURE,
    )
    test_app.include_router(router)

    def override_get_db():
        yield object()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        test_client.cookies.set(
            settings.SESSION_COOKIE_NAME,
            create_authenticated_session_cookie("test_analyst"),
        )
        yield test_client


def make_data_quality_report():
    """Build a valid data quality response for route tests."""

    return {
        "generated_at": GENERATED_AT.isoformat(),
        "totals": {
            "records_read": 5397,
            "records_accepted": 5384,
            "records_rejected": 11,
            "source_duplicates_skipped": 2,
            "records_updated": 0,
            "duplicates_skipped": 5384,
        },
        "datasets": [
            {
                "dataset_name": "customer_profiles",
                "records_read": 300,
                "records_accepted": 300,
                "records_rejected": 0,
                "source_duplicates_skipped": 0,
                "records_updated": 300,
                "duplicates_skipped": 0,
                "status": "completed",
                "last_processed_at": GENERATED_AT.isoformat(),
            }
        ],
        "quarantine_records_total": 11,
        "quarantine_sample": [],
    }


def test_get_data_quality_requires_authentication(client):
    """Unauthenticated requests should receive HTTP 401."""

    client.cookies.clear()

    response = client.get("/api/data-quality")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_get_data_quality_success(client, monkeypatch):
    """Endpoint should return the data quality report."""

    expected_result = make_data_quality_report()

    def mock_generate_report(db):
        return expected_result

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 200

    data = response.json()

    assert data["totals"]["records_read"] == 5397
    assert data["totals"]["records_accepted"] == 5384
    assert data["totals"]["records_rejected"] == 11
    assert data["quarantine_records_total"] == 11
    assert len(data["datasets"]) == 1


def test_get_data_quality_missing_dataset_files(client, monkeypatch):
    """Missing required dataset files should return HTTP 503."""

    def mock_generate_report(db):
        raise FileNotFoundError("Required dataset file not found.")

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Required dataset files are not available."
    )


def test_get_data_quality_inconsistent_data(client, monkeypatch):
    """Inconsistent data should return HTTP 500."""

    def mock_generate_report(db):
        raise ValueError("Data quality counts are inconsistent.")

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Data quality report could not be generated due to inconsistent data."
    )


def test_get_data_quality_calls_service_once(client, monkeypatch):
    """Endpoint should delegate report generation to the API service once."""

    call_count = 0

    def mock_generate_report(db):
        nonlocal call_count
        call_count += 1
        return make_data_quality_report()

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 200
    assert call_count == 1
