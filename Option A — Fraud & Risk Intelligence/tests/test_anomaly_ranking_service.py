
from datetime import datetime, timezone

import pandas as pd
import pytest

from app.database.connection import SessionLocal
from app.anomaly_detection.model_training_service import (
    ModelTrainingService,
)
from app.anomaly_detection.anomaly_scoring_service import (
    AnomalyScoringService,
)
from app.anomaly_detection.anomaly_ranking_service import (
    AnomalyRankingService,
)


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


def test_rank_customers_with_real_anomaly_scores():
    db = SessionLocal()

    try:
        training_result = ModelTrainingService.train(
            db=db,
            as_of=AS_OF,
        )

        scoring_result = AnomalyScoringService.generate_scores(
            db=db,
            training_result=training_result,
            as_of=AS_OF,
        )

        result = AnomalyRankingService.rank_customers(
            scoring_result
        )

        ranking = result["ranking"]
        metadata = result["metadata"]

        # Verify all eligible customers are ranked.
        assert len(ranking) == 300
        assert ranking["customer_id"].nunique() == 300

        # Verify sequential ranking.
        assert ranking["anomaly_rank"].tolist() == list(
            range(1, 301)
        )

        # Verify descending anomaly scores.
        assert ranking["anomaly_score"].is_monotonic_decreasing

        # Verify required output fields.
        assert "customer_id" in ranking.columns
        assert "as_of" in ranking.columns
        assert "anomaly_score" in ranking.columns
        assert "anomaly_rank" in ranking.columns
        assert "is_anomaly" in ranking.columns
        assert "model_version" in ranking.columns
        assert "feature_pipeline_version" in ranking.columns

        # Verify metadata.
        assert metadata["ranked_records"] == 300
        assert metadata["ranking_type"] == "sequential"
        assert metadata["ranking_status"] == "completed"
        assert metadata["is_probability"] is False

        print("\nANOMALY RANKING RESULT")
        for key, value in metadata.items():
            print(f"{key}: {value}")

        print("\nTOP 10 CUSTOMERS")
        print(ranking.head(10).to_string(index=False))

        print("\nANOMALY LABEL DISTRIBUTION")
        print(ranking["is_anomaly"].value_counts())

    finally:
        db.close()


def test_ranking_uses_customer_id_as_tie_breaker():
    scoring_result = {
        "scores": pd.DataFrame(
            {
                "customer_id": [
                    "CUST-003",
                    "CUST-001",
                    "CUST-002",
                    "CUST-004",
                ],
                "anomaly_score": [
                    0.25,
                    0.40,
                    0.40,
                    0.10,
                ],
                "is_anomaly": [
                    True,
                    True,
                    True,
                    False,
                ],
            }
        ),
        "metadata": {
            "model_version": "iforest_v1.0",
            "is_probability": False,
        },
        "dataset_summary": {},
    }

    result = AnomalyRankingService.rank_customers(
        scoring_result
    )

    ranking = result["ranking"]

    assert ranking["customer_id"].tolist() == [
        "CUST-001",
        "CUST-002",
        "CUST-003",
        "CUST-004",
    ]

    assert ranking["anomaly_rank"].tolist() == [
        1, 2, 3, 4
    ]


def test_ranking_rejects_duplicate_customer_ids():
    scoring_result = {
        "scores": pd.DataFrame(
            {
                "customer_id": [
                    "CUST-001",
                    "CUST-001",
                ],
                "anomaly_score": [
                    0.5,
                    0.3,
                ],
                "is_anomaly": [
                    True,
                    False,
                ],
            }
        ),
        "metadata": {},
    }

    with pytest.raises(
        ValueError,
        match="Customer IDs must be unique",
    ):
        AnomalyRankingService.rank_customers(
            scoring_result
        )


def test_ranking_rejects_non_finite_anomaly_scores():
    scoring_result = {
        "scores": pd.DataFrame(
            {
                "customer_id": [
                    "CUST-001",
                    "CUST-002",
                ],
                "anomaly_score": [
                    0.5,
                    float("inf"),
                ],
                "is_anomaly": [
                    True,
                    False,
                ],
            }
        ),
        "metadata": {},
    }

    with pytest.raises(
        ValueError,
        match="must not contain NaN or infinity",
    ):
        AnomalyRankingService.rank_customers(
            scoring_result
        )


def test_ranking_rejects_missing_required_columns():
    scoring_result = {
        "scores": pd.DataFrame(
            {
                "customer_id": ["CUST-001"],
                "anomaly_score": [0.5],
            }
        ),
        "metadata": {},
    }

    with pytest.raises(
        ValueError,
        match="missing required columns",
    ):
        AnomalyRankingService.rank_customers(
            scoring_result
        )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
