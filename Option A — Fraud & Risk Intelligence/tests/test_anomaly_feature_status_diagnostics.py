
from collections import Counter

from app.database.connection import SessionLocal
from app.anomaly_detection.anomaly_dataset_service import (
    AnomalyDatasetService,
    FEATURE_PIPELINE_VERSION,
)
from app.anomaly_detection.feature_preparation_service import (
    FEATURE_COLUMNS,
)

from datetime import datetime, timezone


AS_OF = datetime(
    2026, 10, 31, 17, 0, 0,
    tzinfo=timezone.utc,
)


def main():
    db = SessionLocal()

    try:
        snapshots = AnomalyDatasetService.load_feature_snapshots(
            db=db,
            as_of=AS_OF,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )

        print("=" * 70)
        print("ANOMALY FEATURE STATUS DIAGNOSTICS")
        print("=" * 70)

        print(f"\nTotal snapshots: {len(snapshots)}")

        print("\nTEST 1: STATUS DISTRIBUTION PER FEATURE")

        for feature in FEATURE_COLUMNS:
            status_counts = Counter(
                snapshot["feature_status"][feature]
                for snapshot in snapshots
            )

            print(f"\n{feature}")

            for status, count in sorted(status_counts.items()):
                print(f"  {status}: {count}")

        print("\nTEST 2: INSUFFICIENT FEATURES PER CUSTOMER")

        insufficient_counts = Counter()

        for snapshot in snapshots:
            count = sum(
                1
                for feature in FEATURE_COLUMNS
                if snapshot["feature_status"][feature]
                == "insufficient_history"
            )

            insufficient_counts[count] += 1

        for count, customer_count in sorted(
            insufficient_counts.items()
        ):
            print(
                f"Customers with {count} insufficient features: "
                f"{customer_count}"
            )

        print("\nTEST 3: SAMPLE EXCLUDED CUSTOMERS")

        sample_count = 0

        for snapshot in snapshots:
            insufficient_features = [
                feature
                for feature in FEATURE_COLUMNS
                if snapshot["feature_status"][feature]
                == "insufficient_history"
            ]

            if insufficient_features:
                print(
                    f"\nCustomer: {snapshot['customer_id']}"
                )
                print(
                    f"Insufficient features: "
                    f"{insufficient_features}"
                )

                sample_count += 1

                if sample_count >= 10:
                    break

        print("\nDIAGNOSTICS COMPLETED")

    finally:
        db.close()


if __name__ == "__main__":
    main()
