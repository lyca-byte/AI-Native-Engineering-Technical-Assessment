
import base64
import json
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.method_comparison import router
from app.core import auth
from app.core.config import settings
from app.database.connection import get_db


AS_OF = datetime(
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


def make_completed_comparison(top_n=20):
    """Build a valid completed method comparison response."""

    return {
        "metadata": {
            "evaluation_as_of": AS_OF.isoformat(),
            "feature_pipeline_version": "feature_pipeline_v1.0",
            "rule_method_version": "rules_v1.0",
            "anomaly_model_version": "iforest_v1.0",
            "total_customers_compared": 300,
            "top_n": top_n,
            "effective_top_n": min(top_n, 300),
            "overlap_count": 11,
            "rule_only_count": 9,
            "anomaly_only_count": 9,
            "jaccard_similarity": 0.3793,
            "comparison_status": "completed",
        },
        "comparison": [
            {
                "customer_id": "TEST0001",
                "rule_rank": 1,
                "anomaly_rank": 2,
            }
        ],
    }


def test_get_method_comparison_requires_authentication(client):
    """Unauthenticated requests should receive HTTP 401."""

    client.cookies.clear()

    response = client.get("/api/method-comparison")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_get_method_comparison_success(client, monkeypatch):
    """Endpoint should return a completed comparison."""

    expected_result = make_completed_comparison(top_n=10)

    def mock_compare_methods(db, top_n):
        assert top_n == 10
        return expected_result

    monkeypatch.setattr(
        "app.api.routes.method_comparison.MethodComparisonAPIService.compare_methods",
        mock_compare_methods,
    )

    response = client.get(
        "/api/method-comparison",
        params={"top_n": 10},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["metadata"]["comparison_status"] == "completed"
    assert data["metadata"]["total_customers_compared"] == 300
    assert data["metadata"]["top_n"] == 10
    assert len(data["comparison"]) == 1


def test_get_method_comparison_default_top_n(client, monkeypatch):
    """Endpoint should use top_n=20 when no parameter is supplied."""

    def mock_compare_methods(db, top_n):
        assert top_n == 20
        return make_completed_comparison(top_n=top_n)

    monkeypatch.setattr(
        "app.api.routes.method_comparison.MethodComparisonAPIService.compare_methods",
        mock_compare_methods,
    )

    response = client.get("/api/method-comparison")

    assert response.status_code == 200
    assert response.json()["metadata"]["top_n"] == 20


def test_get_method_comparison_insufficient_data(client, monkeypatch):
    """No feature snapshots should return a valid insufficient-data response."""

    expected_result = {
        "metadata": {
            "comparison_status": "insufficient_data",
            "total_customers_compared": 0,
        },
        "comparison": [],
    }

    monkeypatch.setattr(
        "app.api.routes.method_comparison.MethodComparisonAPIService.compare_methods",
        lambda **kwargs: expected_result,
    )

    response = client.get("/api/method-comparison")

    assert response.status_code == 200

    data = response.json()

    assert data["metadata"]["comparison_status"] == "insufficient_data"
    assert data["metadata"]["total_customers_compared"] == 0
    assert data["comparison"] == []


@pytest.mark.parametrize(
    "top_n",
    ["0", "-1"],
)
def test_get_method_comparison_invalid_top_n(client, top_n):
    """Zero or negative top_n should return HTTP 422."""

    response = client.get(
        "/api/method-comparison",
        params={"top_n": top_n},
    )

    assert response.status_code == 422
