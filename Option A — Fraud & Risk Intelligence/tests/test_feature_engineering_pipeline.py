
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy import func, select

from app.database.connection import SessionLocal
from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)
from app.feature_engineering.feature_aggregation_service import (
    FeatureAggregationService,
)
from app.feature_engineering.feature_persistence_service import (
    FeaturePersistenceService,
)
from app.models import CustomerFeature, CustomerProfile


AS_OF = datetime(2026, 10, 31, 17, 0, 0, tzinfo=timezone.utc)
PIPELINE_VERSION = "feature_pipeline_v1.0"


def run_tests():
    print("STARTING FEATURE ENGINEERING PIPELINE TEST")
    print("=" * 65)

    db = SessionLocal()

    try:
        # TEST 1: LOAD CUSTOMERS
        print("\nTEST 1: LOAD CUSTOMERS")

        customers = db.scalars(
            select(CustomerProfile).order_by(CustomerProfile.customer_id)
        ).all()

        customer_ids = [customer.customer_id for customer in customers]

        assert len(customer_ids) == 300
        assert len(set(customer_ids)) == 300

        print(f"Customers loaded: {len(customer_ids)}")
        print("All customer IDs are unique.")

        # TEST 2: CREATE FEATURE CONTEXT
        print("\nTEST 2: CREATE FEATURE CONTEXT")

        context = FeatureEngineeringService.create_feature_context(AS_OF)

        assert context["as_of"] == AS_OF
        assert context["feature_pipeline_version"] == PIPELINE_VERSION
        assert context["windows"]["7d"]["status"] == "complete"
        assert context["windows"]["30d"]["status"] == "complete"

        print(f"as_of: {context['as_of']}")
        print("7-day history coverage: complete")
        print("30-day history coverage: complete")

        # TEST 3: CALCULATE AND PERSIST ALL CUSTOMER FEATURES
        print("\nTEST 3: CALCULATE AND PERSIST CUSTOMER FEATURES")

        first_run_actions = Counter()
        feature_status_counts = Counter()

        for index, customer_id in enumerate(customer_ids, start=1):
            result = FeaturePersistenceService.calculate_and_persist(
                db,
                customer_id,
                context,
            )

            assert result["customer_id"] == customer_id
            assert result["feature_pipeline_version"] == PIPELINE_VERSION
            assert set(result["features"]) == set(
                FeatureAggregationService.FEATURE_NAMES
            )
            assert set(result["feature_status"]) == set(
                FeatureAggregationService.FEATURE_NAMES
            )

            first_run_actions[result["action"]] += 1
            feature_status_counts.update(result["feature_status"].values())

            if index % 50 == 0:
                print(f"Processed customers: {index}/{len(customer_ids)}")

        print("\nFIRST RUN SUMMARY")
        print(f"Inserted snapshots: {first_run_actions['inserted']}")
        print(f"Updated snapshots: {first_run_actions['updated']}")

        # TEST 4: VERIFY PERSISTED SNAPSHOTS
        print("\nTEST 4: VERIFY PERSISTED SNAPSHOTS")

        snapshot_query = select(CustomerFeature).where(
            CustomerFeature.as_of == AS_OF,
            CustomerFeature.feature_pipeline_version == PIPELINE_VERSION,
        )

        snapshots = db.scalars(snapshot_query).all()

        assert len(snapshots) == len(customer_ids)

        persisted_customer_ids = {
            snapshot.customer_id for snapshot in snapshots
        }

        assert persisted_customer_ids == set(customer_ids)

        for snapshot in snapshots:
            assert set(snapshot.features) == set(
                FeatureAggregationService.FEATURE_NAMES
            )
            assert set(snapshot.feature_status) == set(
                FeatureAggregationService.FEATURE_NAMES
            )

        print(f"Persisted snapshots: {len(snapshots)}")
        print("All 300 customers have one snapshot.")
        print("All snapshots contain eight features and eight statuses.")

        # TEST 5: FEATURE STATUS SUMMARY
        print("\nTEST 5: FEATURE STATUS SUMMARY")

        print("Feature status counts across all customers:")

        for status, count in sorted(feature_status_counts.items()):
            print(f"{status}: {count}")

        print(
            "Note: Different features may have different history statuses."
        )

        # TEST 6: IDEMPOTENCY
        print("\nTEST 6: REPEAT PIPELINE / IDEMPOTENCY")

        second_run_actions = Counter()

        for index, customer_id in enumerate(customer_ids, start=1):
            result = FeaturePersistenceService.calculate_and_persist(
                db,
                customer_id,
                context,
            )

            second_run_actions[result["action"]] += 1

            if index % 50 == 0:
                print(f"Reprocessed customers: {index}/{len(customer_ids)}")

        assert second_run_actions["inserted"] == 0
        assert second_run_actions["updated"] == len(customer_ids)

        final_snapshot_count = db.scalar(
            select(func.count()).select_from(CustomerFeature).where(
                CustomerFeature.as_of == AS_OF,
                CustomerFeature.feature_pipeline_version == PIPELINE_VERSION,
            )
        )

        assert final_snapshot_count == len(customer_ids)

        print(f"Inserted on second run: {second_run_actions['inserted']}")
        print(f"Updated on second run: {second_run_actions['updated']}")
        print(f"Final snapshot count: {final_snapshot_count}")
        print("No duplicate snapshots were created.")

        # TEST 7: FINAL DATABASE COUNTS
        print("\nTEST 7: FINAL DATABASE VERIFICATION")

        total_customer_features = db.scalar(
            select(func.count()).select_from(CustomerFeature)
        )

        print(f"Total customer feature snapshots: {total_customer_features}")
        print(f"Snapshots for current as_of: {final_snapshot_count}")
        print(f"Feature pipeline version: {PIPELINE_VERSION}")

        print("\nALL FEATURE ENGINEERING PIPELINE TESTS PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    run_tests()
