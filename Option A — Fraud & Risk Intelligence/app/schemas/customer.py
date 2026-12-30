
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.risk import (
    RuleBasedRiskResponse,
    AnomalyRiskResponse,
)
from app.schemas.review import ReviewResponse


class CustomerBaseSchema(BaseModel):
    """Shared customer profile fields."""

    customer_id: str
    full_name: str
    account_status: str


class CustomerListItemSchema(CustomerBaseSchema):
    """Customer information displayed in the customer list."""

    registration_date: datetime


class CustomerListResponse(BaseModel):
    """Response containing the customer list."""

    total: int
    customers: list[CustomerListItemSchema]


class CustomerProfileSchema(CustomerBaseSchema):
    """Complete customer profile information."""

    email: str
    phone_number: str
    registration_date: datetime
    legacy_blocked: bool

    model_config = ConfigDict(from_attributes=True)


class LoginEventSchema(BaseModel):
    """Customer login event information."""

    event_id: str
    device_id: str
    event_timestamp: datetime
    ip_address: str
    location: str
    login_status: str

    model_config = ConfigDict(from_attributes=True)


class TransactionSchema(BaseModel):
    """Customer transaction information."""

    transaction_id: str
    device_id: str
    transaction_timestamp: datetime
    amount: Decimal
    transaction_type: str
    transaction_status: str
    merchant_id: str

    model_config = ConfigDict(from_attributes=True)


class DeviceSchema(BaseModel):
    """Device information associated with customer activity."""

    device_id: str
    device_type: str
    operating_system: str
    browser: str
    first_seen_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CustomerDetailResponse(BaseModel):
    """Complete customer investigation detail response."""

    profile: CustomerProfileSchema

    login_events: list[LoginEventSchema]
    transactions: list[TransactionSchema]
    devices: list[DeviceSchema]

    rule_based_risk: RuleBasedRiskResponse | None = None
    anomaly_risk: AnomalyRiskResponse | None = None

    risk_assessment_status: Literal[
        "not_evaluated",
        "insufficient_data",
        "incomplete",
        "completed",
    ] = "not_evaluated"

    risk_assessment_message: str | None = None
    risk_as_of: datetime | None = None
    feature_pipeline_version: str | None = None

    investigation_reviews: list[ReviewResponse] = Field(
        default_factory=list
    )
