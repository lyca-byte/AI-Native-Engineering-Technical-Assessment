
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer_feature import CustomerFeature

from app.evaluation.rule_based_batch_service import (
    RuleBasedBatchService,
)
from app.evaluation.anomaly_based_batch_service import (
    AnomalyBasedBatchService,
)
from app.evaluation.method_comparison_service import (
    MethodComparisonService,
)


class MethodComparisonAPIService:
    """
    API service for comparing Rule-Based and Isolation Forest results.

    Reuses existing batch evaluation and method comparison services.
    Does not train models or persist evaluation results.
    """

    @staticmethod
    def dataframe_to_records(dataframe) -> list[dict[str, Any]]:
        """
        Convert a pandas DataFrame into JSON-compatible records.

        Pandas handles timestamps and NumPy values during serialization.
        Missing numeric values are converted to JSON null.
        """

        if dataframe.empty:
            return []

        serialized = dataframe.to_json(
            orient="records",
            date_format="iso",
        )

        return json.loads(serialized)

    @classmethod
    def compare_methods(
        cls,
        db: Session,
        top_n: int = 20,
    ) -> dict[str, Any]:
        """
        Compare both methods using the latest available feature snapshot.

        Returns comparison records and comparison metadata.
        """

        if (
            isinstance(top_n, bool)
            or not isinstance(top_n, int)
            or top_n < 1
        ):
            raise ValueError("top_n must be a positive integer.")

        snapshot_statement = (
            select(CustomerFeature)
            .order_by(
                CustomerFeature.as_of.desc(),
                CustomerFeature.customer_id.asc(),
            )
            .limit(1)
        )

        snapshot = db.scalars(snapshot_statement).first()

        if snapshot is None:
            return {
                "metadata": {
                    "comparison_status": "insufficient_data",
                    "total_customers_compared": 0,
                },
                "comparison": [],
            }

        as_of = snapshot.as_of

        if as_of.tzinfo is None:
            from datetime import timezone

            as_of = as_of.replace(tzinfo=timezone.utc)
        else:
            as_of = as_of.astimezone(timezone.utc)

        feature_pipeline_version = (
            snapshot.feature_pipeline_version
        )

        rule_batch = RuleBasedBatchService.evaluate_batch(
            db=db,
            as_of=as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        anomaly_batch = AnomalyBasedBatchService.evaluate_batch(
            db=db,
            as_of=as_of,
            feature_pipeline_version=feature_pipeline_version,
        )

        comparison_result = MethodComparisonService.compare(
            rule_batch_result=rule_batch,
            anomaly_batch_result=anomaly_batch,
            top_n=top_n,
        )

        return {
            "metadata": comparison_result["metadata"],
            "comparison": cls.dataframe_to_records(
                comparison_result["comparison"]
            ),
        }
