
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class RuleBasedRiskResponse(BaseModel):
    """Rule-Based risk scoring result for one customer."""

    customer_id: str
    risk_score: float
    risk_category: str
    triggered_rules: list[str]
    reason_codes: list[str]
    insufficient_evidence_rules: list[str]
    evidence: dict[str, Any]
    method_version: str
    as_of: datetime
    is_probability: bool = False


class AnomalyRiskResponse(BaseModel):
    """Isolation Forest anomaly scoring result for one customer."""

    customer_id: str
    anomaly_score: float
    anomaly_rank: int
    is_anomaly: bool
    model_version: str
    as_of: datetime
    is_probability: bool = False


class ExcludedReviewQueueCustomerSchema(BaseModel):
    """Customer excluded from Isolation Forest review queue."""

    customer_id: str
    exclusion_reason: str
    insufficient_features: list[str]


class ReviewQueueItemSchema(BaseModel):
    """One customer entry in the investigation review queue."""

    customer_id: str
    customer_name: str

    selected_method: Literal["rule_based", "isolation_forest"]
    priority_rank: int

    risk_score: float | None = None
    risk_category: str | None = None

    anomaly_score: float | None = None
    anomaly_rank: int | None = None
    is_anomaly: bool | None = None

    reason_codes: list[str] = Field(default_factory=list)
    evidence: dict[str, Any] = Field(default_factory=dict)

    method_version: str
    as_of: datetime
    investigation_status: str

    @model_validator(mode="after")
    def validate_selected_method(self):
        """Ensure the queue entry contains the selected method's score."""

        if self.selected_method == "rule_based":
            if self.risk_score is None or self.risk_category is None:
                raise ValueError(
                    "Rule-Based queue items require risk_score "
                    "and risk_category."
                )

            if (
                self.anomaly_score is not None
                or self.anomaly_rank is not None
            ):
                raise ValueError(
                    "Rule-Based queue items must not contain "
                    "Isolation Forest scores or ranks."
                )

        elif self.selected_method == "isolation_forest":
            if (
                self.anomaly_score is None
                or self.anomaly_rank is None
                or self.is_anomaly is None
            ):
                raise ValueError(
                    "Isolation Forest queue items require "
                    "anomaly_score, anomaly_rank, and is_anomaly."
                )

            if (
                self.risk_score is not None
                or self.risk_category is not None
            ):
                raise ValueError(
                    "Isolation Forest queue items must not contain "
                    "Rule-Based scores or categories."
                )

        return self


class ReviewQueueResponse(BaseModel):
    """Investigation queue response."""

    selected_method: Literal["rule_based", "isolation_forest"]
    total: int
    as_of: datetime
    method_version: str
    customers: list[ReviewQueueItemSchema]

    excluded_total: int = 0
    excluded_customers: list[ExcludedReviewQueueCustomerSchema] = (
        Field(default_factory=list)
    )


class MethodComparisonSummarySchema(BaseModel):
    """Summary of a completed comparison between both methods."""

    evaluation_as_of: datetime
    feature_pipeline_version: str
    rule_method_version: str
    anomaly_model_version: str

    total_customers_compared: int
    top_n: int
    effective_top_n: int

    overlap_count: int
    rule_only_count: int
    anomaly_only_count: int

    jaccard_similarity: float
    comparison_status: Literal["completed"]


class MethodComparisonInsufficientDataSchema(BaseModel):
    """Metadata when comparison cannot run due to missing data."""

    comparison_status: Literal["insufficient_data"]
    total_customers_compared: int


class MethodComparisonResponse(BaseModel):
    """Method comparison response for completed or insufficient data."""

    metadata: (
        MethodComparisonSummarySchema
        | MethodComparisonInsufficientDataSchema
    )
    comparison: list[dict[str, Any]]