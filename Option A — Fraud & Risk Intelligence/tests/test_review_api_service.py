
from datetime import datetime, timezone, timedelta

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models import (
    CustomerProfile,
    InvestigationReview,
)
from app.schemas.review import ReviewCreateRequest
from app.api.review_api_service import ReviewAPIService


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database for testing."""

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
def sample_customer(db_session):
    """Create a customer fixture."""

    customer = CustomerProfile(
        customer_id="TEST0001",
        full_name="Test Customer",
        email="test@example.com",
        phone_number="080000000001",
        registration_date=datetime(
            2026, 1, 1, tzinfo=timezone.utc
        ),
        account_status="Active",
        legacy_blocked=False,
    )

    db_session.add(customer)
    db_session.commit()

    return customer


def test_create_review_success(db_session, sample_customer):
    """A review should be stored and returned successfully."""

    request = ReviewCreateRequest(
        outcome="confirmed_fraud",
        analyst_note="Suspicious transaction pattern identified.",
    )

    result = ReviewAPIService.create_review(
        db=db_session,
        customer_id=sample_customer.customer_id,
        request=request,
    )

    assert result is not None
    assert result.customer_id == "TEST0001"
    assert result.outcome == "confirmed_fraud"
    assert result.analyst_note == (
        "Suspicious transaction pattern identified."
    )
    assert result.review_id is not None
    assert result.review_timestamp.tzinfo is not None

    stored_review = db_session.get(
        InvestigationReview,
        result.review_id,
    )

    assert stored_review is not None
    assert stored_review.customer_id == "TEST0001"


def test_create_review_customer_not_found(db_session):
    """Creating a review for an unknown customer returns None."""

    request = ReviewCreateRequest(
        outcome="confirmed_legitimate",
        analyst_note="No suspicious activity found.",
    )

    result = ReviewAPIService.create_review(
        db=db_session,
        customer_id="UNKNOWN999",
        request=request,
    )

    assert result is None

    total = db_session.query(
        InvestigationReview
    ).count()

    assert total == 0


def test_get_customer_review_history(
    db_session,
    sample_customer,
):
    """Review history should return all reviews for a customer."""

    first_review = InvestigationReview(
        customer_id="TEST0001",
        outcome="inconclusive",
        analyst_note="Initial investigation.",
        review_timestamp=datetime(
            2026, 12, 1, tzinfo=timezone.utc
        ),
    )

    second_review = InvestigationReview(
        customer_id="TEST0001",
        outcome="confirmed_fraud",
        analyst_note="Additional evidence found.",
        review_timestamp=datetime(
            2026, 12, 2, tzinfo=timezone.utc
        ),
    )

    db_session.add_all([
        first_review,
        second_review,
    ])
    db_session.commit()

    result = ReviewAPIService.get_customer_review_history(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result is not None
    assert result.customer_id == "TEST0001"
    assert result.total == 2
    assert len(result.reviews) == 2

    assert result.reviews[0].outcome == "confirmed_fraud"
    assert result.reviews[1].outcome == "inconclusive"


def test_get_customer_review_history_empty(
    db_session,
    sample_customer,
):
    """A customer without reviews should receive an empty history."""

    result = ReviewAPIService.get_customer_review_history(
        db=db_session,
        customer_id="TEST0001",
    )

    assert result is not None
    assert result.customer_id == "TEST0001"
    assert result.total == 0
    assert result.reviews == []


def test_get_customer_review_history_customer_not_found(
    db_session,
):
    """Unknown customers should return None."""

    result = ReviewAPIService.get_customer_review_history(
        db=db_session,
        customer_id="UNKNOWN999",
    )

    assert result is None
