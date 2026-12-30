
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.customer_profile import CustomerProfile
from app.models.login_event import LoginEvent
from app.models.transaction import Transaction
from app.models.device import Device
from app.models.investigation_review import InvestigationReview

from app.schemas.customer import (
    CustomerListResponse,
    CustomerListItemSchema,
    CustomerDetailResponse,
)

from app.schemas.risk import (
    RuleBasedRiskResponse,
    AnomalyRiskResponse,
)

from app.api.review_api_service import ReviewAPIService
from app.api.risk_api_service import RiskAPIService


class CustomerAPIService:
    """Read-only service for customer API operations."""

    @staticmethod
    def list_customers(
        db: Session,
        skip: int = 0,
        limit: int = 100,
    ) -> CustomerListResponse:
        """Retrieve customers with deterministic pagination."""

        if skip < 0:
            raise ValueError("skip cannot be negative.")

        if limit < 1:
            raise ValueError("limit must be greater than zero.")

        total = db.scalar(
            select(func.count()).select_from(CustomerProfile)
        )

        statement = (
            select(CustomerProfile)
            .order_by(CustomerProfile.customer_id.asc())
            .offset(skip)
            .limit(limit)
        )

        customer_records = db.scalars(statement).all()

        customers = [
            CustomerListItemSchema.model_validate(
                customer,
                from_attributes=True,
            )
            for customer in customer_records
        ]

        return CustomerListResponse(
            total=total or 0,
            customers=customers,
        )

    @staticmethod
    def get_customer_detail(
        db: Session,
        customer_id: str,
    ) -> CustomerDetailResponse | None:
        """Retrieve customer profile, activity, risk, and review history."""

        customer = db.get(CustomerProfile, customer_id)

        if customer is None:
            return None

        # Retrieve login history, newest first.
        login_statement = (
            select(LoginEvent)
            .where(LoginEvent.customer_id == customer_id)
            .order_by(
                LoginEvent.event_timestamp.desc(),
                LoginEvent.event_id.asc(),
            )
        )
        login_events = db.scalars(login_statement).all()

        # Retrieve transaction history, newest first.
        transaction_statement = (
            select(Transaction)
            .where(Transaction.customer_id == customer_id)
            .order_by(
                Transaction.transaction_timestamp.desc(),
                Transaction.transaction_id.asc(),
            )
        )
        transactions = db.scalars(transaction_statement).all()

        # Derive customer device history from login and transaction events.
        device_ids = {
            event.device_id
            for event in login_events
            if event.device_id
        }

        device_ids.update(
            transaction.device_id
            for transaction in transactions
            if transaction.device_id
        )

        devices = []

        if device_ids:
            device_statement = (
                select(Device)
                .where(Device.device_id.in_(device_ids))
                .order_by(Device.device_id.asc())
            )
            devices = db.scalars(device_statement).all()

        # Retrieve investigation reviews, newest first.
        review_statement = (
            select(InvestigationReview)
            .where(
                InvestigationReview.customer_id == customer_id
            )
            .order_by(
                InvestigationReview.review_timestamp.desc(),
                InvestigationReview.review_id.asc(),
            )
        )

        review_records = db.scalars(review_statement).all()

        investigation_reviews = [
            ReviewAPIService.to_review_response(review)
            for review in review_records
        ]

        # Retrieve the customer's latest risk assessment.
        risk_result = RiskAPIService.get_customer_risk(
            db=db,
            customer_id=customer_id,
        )

        rule_based_risk = None
        anomaly_risk = None

        risk_assessment_status = "not_evaluated"
        risk_assessment_message = None
        risk_as_of = None
        feature_pipeline_version = None

        if risk_result is not None:
            risk_assessment_status = risk_result["status"]
            risk_assessment_message = risk_result.get("message")
            risk_as_of = risk_result.get("as_of")
            feature_pipeline_version = (
                risk_result.get("feature_pipeline_version")
            )

            if risk_result.get("rule_based") is not None:
                rule_based_risk = RuleBasedRiskResponse.model_validate(
                    risk_result["rule_based"]
                )

            if risk_result.get("isolation_forest") is not None:
                anomaly_risk = AnomalyRiskResponse.model_validate(
                    risk_result["isolation_forest"]
                )

        return CustomerDetailResponse(
            profile=customer,
            login_events=login_events,
            transactions=transactions,
            devices=devices,
            rule_based_risk=rule_based_risk,
            anomaly_risk=anomaly_risk,
            risk_assessment_status=risk_assessment_status,
            risk_assessment_message=risk_assessment_message,
            risk_as_of=risk_as_of,
            feature_pipeline_version=feature_pipeline_version,
            investigation_reviews=investigation_reviews,
        )
