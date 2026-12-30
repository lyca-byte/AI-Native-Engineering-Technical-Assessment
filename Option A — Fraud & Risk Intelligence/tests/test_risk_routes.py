
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.risk import router
from app.core import auth
from app.database.connection import get_db
from app.schemas.risk import (
    ReviewQueueItemSchema,
    ReviewQueueResponse,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, tzinfo=timezone.utc
)


@pytest.fixture
def client(monkeypatch):
    """Create an authenticated test client with a dummy database dependency."""

    monkeypatch.setattr(
        auth.settings,
        "ANALYST_USERNAME",
        "test_analyst",
    )

    app = FastAPI()

    app.add_middleware(
        SessionMiddleware,
        secret_key="test-session-secret-key-for-route-tests",
        session_cookie=auth.settings.SESSION_COOKIE_NAME,
        max_age=auth.settings.SESSION_MAX_AGE_SECONDS,
        same_site="lax",
        https_only=False,
    )

    app.include_router(router)

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db

    @app.get("/test-session")
    def create_test_session(request: Request):
        """Create an authenticated analyst session for testing."""

        request.session["analyst_username"] = "test_analyst"
        request.session["csrf_token"] = "test-csrf-token"

        return {"status": "authenticated"}

    test_client = TestClient(app)

    session_response = test_client.get("/test-session")
    assert session_response.status_code == 200

    return test_client


def make_review_queue(
    selected_method="rule_based",
):
    """Build a valid review queue response for route tests."""

    if selected_method == "rule_based":
        customer = ReviewQueueItemSchema(
            customer_id="TEST0001",
            customer_name="Test Customer",
            selected_method="rule_based",
            priority_rank=1,
            risk_score=45.0,
            risk_category="Medium",
            reason_codes=["REPEATED_FAILED_LOGINS"],
            evidence={},
            method_version="rules_v1.0",
            as_of=AS_OF,
            investigation_status="pending",
        )
    else:
        customer = ReviewQueueItemSchema(
            customer_id="TEST0001",
            customer_name="Test Customer",
            selected_method="isolation_forest",
            priority_rank=1,
            anomaly_score=0.75,
            anomaly_rank=1,
            is_anomaly=True,
            reason_codes=[],
            evidence={},
            method_version="iforest_v1.0",
            as_of=AS_OF,
            investigation_status="pending",
        )

    return ReviewQueueResponse(
        selected_method=selected_method,
        total=1,
        as_of=AS_OF,
        method_version=customer.method_version,
        customers=[customer],
        excluded_total=0,
        excluded_customers=[],
    )


def test_get_customer_risk_success(client, monkeypatch):
    """Existing customer should return both risk assessments."""

    expected_result = {
        "customer_id": "TEST0001",
        "as_of": AS_OF.isoformat(),
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "rule_based": {
            "risk_score": 45.0,
        },
        "isolation_forest": {
            "anomaly_score": 0.75,
        },
        "status": "completed",
        "message": None,
    }

    monkeypatch.setattr(
        "app.api.routes.risk.RiskAPIService.get_customer_risk",
        lambda **kwargs: expected_result,
    )

    response = client.get(
        "/api/customers/TEST0001/risk"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["customer_id"] == "TEST0001"
    assert data["status"] == "completed"
    assert data["rule_based"]["risk_score"] == 45.0
    assert data["isolation_forest"]["anomaly_score"] == 0.75


def test_get_customer_risk_not_found(client, monkeypatch):
    """Unknown customer should return HTTP 404."""

    monkeypatch.setattr(
        "app.api.routes.risk.RiskAPIService.get_customer_risk",
        lambda **kwargs: None,
    )

    response = client.get(
        "/api/customers/UNKNOWN999/risk"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Customer 'UNKNOWN999' not found."
    )


@pytest.mark.parametrize(
    "selected_method",
    [
        "rule_based",
        "isolation_forest",
    ],
)
def test_get_review_queue_success(
    client,
    monkeypatch,
    selected_method,
):
    """Review queue should use the selected method."""

    expected_result = make_review_queue(selected_method)

    def mock_get_review_queue(db, selected_method):
        return expected_result

    monkeypatch.setattr(
        "app.api.routes.risk.ReviewQueueAPIService.get_review_queue",
        mock_get_review_queue,
    )

    response = client.get(
        "/api/review-queue",
        params={"selected_method": selected_method},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["selected_method"] == selected_method
    assert data["total"] == 1
    assert len(data["customers"]) == 1

    customer = data["customers"][0]

    if selected_method == "rule_based":
        assert customer["risk_score"] == 45.0
        assert customer["risk_category"] == "Medium"
        assert customer["anomaly_score"] is None
    else:
        assert customer["anomaly_score"] == 0.75
        assert customer["anomaly_rank"] == 1
        assert customer["risk_score"] is None


def test_get_review_queue_default_method(
    client,
    monkeypatch,
):
    """Review queue should default to Rule-Based."""

    def mock_get_review_queue(db, selected_method):
        assert selected_method == "rule_based"
        return make_review_queue(selected_method)

    monkeypatch.setattr(
        "app.api.routes.risk.ReviewQueueAPIService.get_review_queue",
        mock_get_review_queue,
    )

    response = client.get("/api/review-queue")

    assert response.status_code == 200
    assert response.json()["selected_method"] == "rule_based"


def test_get_review_queue_invalid_method(client):
    """Unsupported method should return HTTP 422."""

    response = client.get(
        "/api/review-queue",
        params={"selected_method": "unknown_method"},
    )

    assert response.status_code == 422


def test_get_review_queue_without_feature_snapshot(
    client,
    monkeypatch,
):
    """Missing feature snapshots should return HTTP 503."""

    monkeypatch.setattr(
        "app.api.routes.risk.ReviewQueueAPIService.get_review_queue",
        lambda **kwargs: (_ for _ in ()).throw(
            ValueError(
                "No feature snapshots are available for the review queue."
            )
        ),
    )

    response = client.get("/api/review-queue")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "No feature snapshots are available for the review queue."
    )
