
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.customers import router
from app.core import auth
from app.database.base import Base
from app.database.connection import get_db
from app.models import CustomerProfile


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def sample_customers(db_session):
    """Insert sample customers for route tests."""

    customers = [
        CustomerProfile(
            customer_id="TEST0002",
            full_name="Customer Two",
            email="customer2@example.com",
            phone_number="080000000002",
            registration_date=datetime(
                2026, 1, 2, tzinfo=timezone.utc
            ),
            account_status="Inactive",
            legacy_blocked=False,
        ),
        CustomerProfile(
            customer_id="TEST0001",
            full_name="Customer One",
            email="customer1@example.com",
            phone_number="080000000001",
            registration_date=datetime(
                2026, 1, 1, tzinfo=timezone.utc
            ),
            account_status="Active",
            legacy_blocked=False,
        ),
    ]

    db_session.add_all(customers)
    db_session.commit()

    return customers


@pytest.fixture
def client(db_session, monkeypatch):
    """Create an authenticated test client using an isolated database."""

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
        yield db_session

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


def test_list_customers_success(client, sample_customers):
    """Customer list should return sorted records."""

    response = client.get("/api/customers")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["customers"]) == 2

    customer_ids = [
        customer["customer_id"]
        for customer in data["customers"]
    ]

    assert customer_ids == ["TEST0001", "TEST0002"]


def test_list_customers_pagination(client, sample_customers):
    """Customer list should respect skip and limit."""

    response = client.get(
        "/api/customers",
        params={"skip": 1, "limit": 1},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["customers"]) == 1
    assert data["customers"][0]["customer_id"] == "TEST0002"


@pytest.mark.parametrize(
    "params",
    [
        {"skip": -1},
        {"limit": 0},
    ],
)
def test_list_customers_invalid_pagination(client, params):
    """Invalid pagination parameters should return HTTP 422."""

    response = client.get(
        "/api/customers",
        params=params,
    )

    assert response.status_code == 422


def test_get_customer_detail_success(
    client,
    sample_customers,
    monkeypatch,
):
    """Existing customer should return investigation detail."""

    monkeypatch.setattr(
        "app.api.customer_api_service.RiskAPIService.get_customer_risk",
        lambda **kwargs: None,
    )

    response = client.get("/api/customers/TEST0001")

    assert response.status_code == 200

    data = response.json()

    assert data["profile"]["customer_id"] == "TEST0001"
    assert data["profile"]["full_name"] == "Customer One"
    assert data["login_events"] == []
    assert data["transactions"] == []
    assert data["devices"] == []
    assert data["risk_assessment_status"] == "not_evaluated"
    assert data["investigation_reviews"] == []


def test_get_customer_detail_not_found(client):
    """Unknown customer should return HTTP 404."""

    response = client.get("/api/customers/UNKNOWN999")

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Customer 'UNKNOWN999' not found."
    )
