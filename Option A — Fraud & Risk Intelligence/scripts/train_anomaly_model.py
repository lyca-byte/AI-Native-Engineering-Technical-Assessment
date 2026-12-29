# entry point untuk menjalankan workflow training secara praktis.
import argparse
from datetime import datetime, timezone

from app.database.connection import SessionLocal
from app.anomaly_detection.model_training_service import (
    ModelTrainingService,
)
from app.anomaly_detection.model_persistence_service import (
    ModelPersistenceService,
)


def parse_as_of(value: str) -> datetime:
    """Parse an ISO 8601 timestamp and normalize it to UTC."""

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError:
        raise argparse.ArgumentTypeError(
            "as_of must be a valid ISO 8601 timestamp."
        ) from None

    if parsed.tzinfo is None:
        raise argparse.ArgumentTypeError(
            "as_of must include a timezone."
        )

    return parsed.astimezone(timezone.utc)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Train and persist the RiskLens Isolation Forest model."
        )
    )

    parser.add_argument(
        "--as-of",
        type=parse_as_of,
        default=datetime(
            2026, 10, 31, 17, 0, 0,
            tzinfo=timezone.utc,
        ),
        help=(
            "Point-in-time training cutoff in ISO 8601 format. "
            "Default: 2026-10-31T17:00:00+00:00"
        ),
    )

    args = parser.parse_args()

    db = SessionLocal()

    try:
        print("=" * 60)
        print("RISK LENS - ANOMALY MODEL TRAINING")
        print("=" * 60)

        print(f"Training as_of: {args.as_of.isoformat()}")

        # Step 1: Train the model.
        print("\n[1/2] Training Isolation Forest...")

        training_result = ModelTrainingService.train(
            db=db,
            as_of=args.as_of,
        )

        metadata = training_result["metadata"]

        print("Training completed.")
        print(f"Model version: {metadata['model_version']}")
        print(
            f"Feature pipeline version: "
            f"{metadata['feature_pipeline_version']}"
        )
        print(
            f"Training records: "
            f"{metadata['training_records']}"
        )
        print(
            f"Excluded records: "
            f"{metadata['excluded_records']}"
        )

        # Step 2: Persist the fitted model.
        print("\n[2/2] Saving model artifacts...")

        save_result = ModelPersistenceService.save(
            training_result=training_result,
        )

        print("Model saved successfully.")
        print(f"Model path: {save_result['model_path']}")
        print(f"Config path: {save_result['config_path']}")

        print("\nTRAINING SUMMARY")
        print(f"Status: {save_result['status']}")
        print(
            f"Training records: "
            f"{save_result['training_records']}"
        )
        print("=" * 60)

    except Exception as exc:
        print(f"\nTraining failed: {exc}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
