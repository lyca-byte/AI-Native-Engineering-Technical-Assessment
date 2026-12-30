
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.customer_profile import CustomerProfile
from app.models.investigation_review import InvestigationReview
from app.schemas.review import (
    CustomerReviewHistoryResponse,
    ReviewCreateRequest,
    ReviewResponse,
)


class ReviewAPIService:
    """Service for creating and retrieving analyst investigation reviews."""

    @staticmethod
    def normalize_database_datetime(
        value: datetime,
    ) -> datetime:
        """Interpret naive SQLite datetimes as UTC."""

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)

    @classmethod
    def to_review_response(
        cls,
        review: InvestigationReview,
    ) -> ReviewResponse:
        """Convert an ORM review into a timezone-aware API response."""

        response = ReviewResponse.model_validate(
            review,
            from_attributes=True,
        )

        return response.model_copy(
            update={
                "review_timestamp": cls.normalize_database_datetime(
                    response.review_timestamp
                )
            }
        )

    @staticmethod
    def create_review(
        db: Session,
        customer_id: str,
        request: ReviewCreateRequest,
    ) -> ReviewResponse | None:
        """Store a new analyst investigation review."""

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            return None

        review = InvestigationReview(
            customer_id=customer_id,
            outcome=request.outcome,
            analyst_note=request.analyst_note,
        )

        try:
            db.add(review)
            db.commit()
            db.refresh(review)

        except Exception:
            db.rollback()
            raise

        return ReviewAPIService.to_review_response(review)

    @classmethod
    def get_customer_review_history(
        cls,
        db: Session,
        customer_id: str,
    ) -> CustomerReviewHistoryResponse | None:
        """Retrieve investigation history for one customer."""

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            return None

        count_statement = (
            select(func.count())
            .select_from(InvestigationReview)
            .where(
                InvestigationReview.customer_id == customer_id
            )
        )

        total = db.scalar(count_statement) or 0

        history_statement = (
            select(InvestigationReview)
            .where(
                InvestigationReview.customer_id == customer_id
            )
            .order_by(
                InvestigationReview.review_timestamp.desc(),
                InvestigationReview.review_id.asc(),
            )
        )

        review_records = db.scalars(history_statement).all()

        reviews = [
            cls.to_review_response(review)
            for review in review_records
        ]

        return CustomerReviewHistoryResponse(
            customer_id=customer_id,
            total=total,
            reviews=reviews,
        )
