
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.feature_engineering.feature_aggregation_service import (
    FeatureAggregationService,
)
from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)
from app.models import CustomerProfile, Device, LoginEvent, Transaction


UTC = timezone.utc

AS_OF = datetime(2026, 10, 15, 17, 0, 0, tzinfo=UTC)
WINDOW_7D_START = AS_OF - timedelta(days=7)
WINDOW_30D_START = AS_OF - timedelta(days=30)


def create_customer(customer_id, registration_date):
    return CustomerProfile(
        customer_id=customer_id,
        full_name=f"Test Customer {customer_id}",
        email=f"{customer_id.lower()}@example.com",
        phone_number="081234567890",
        registration_date=registration_date,
        account_status="Active",
        legacy_blocked=False,
    )


def create_device(device_id):
    return Device(
        device_id=device_id,
        device_type="Smartphone",
        operating_system="Android",
        browser="Chrome",
        first_seen_at=datetime(2026, 8, 1, tzinfo=UTC),
    )


def create_login(
    event_id,
    customer_id,
    device_id,
    timestamp,
    ip_address,
    status,
):
    return LoginEvent(
        event_id=event_id,
        customer_id=customer_id,
        device_id=device_id,
        event_timestamp=timestamp,
        ip_address=ip_address,
        location="Bandung",
        login_status=status,
    )


def create_transaction(
    transaction_id,
    customer_id,
    device_id,
    timestamp,
    amount,
    status,
):
    return Transaction(
        transaction_id=transaction_id,
        customer_id=customer_id,
        device_id=device_id,
        transaction_timestamp=timestamp,
        amount=Decimal(str(amount)),
        transaction_type="Transfer",
        transaction_status=status,
        merchant_id="MERCHANT-001",
    )


def run_tests():
    print("STARTING FEATURE AGGREGATION SERVICE TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_feature_aggregation.db"

        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )

        Base.metadata.create_all(bind=engine)

        TestSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
        )

        db = TestSessionLocal()

        try:
            # --------------------------------------------------
            # TEST DATA SETUP
            # --------------------------------------------------

            db.add_all([
                create_customer(
                    "CUST-AGG-001",
                    datetime(2026, 9, 1, 17, 0, 0, tzinfo=UTC),
                ),
                create_customer(
                    "CUST-AGG-002",
                    datetime(2026, 9, 1, 17, 0, 0, tzinfo=UTC),
                ),
            ])

            db.add_all([
                create_device("DEVICE-001"),
                create_device("DEVICE-002"),
                create_device("DEVICE-003"),
            ])

            db.commit()

            print("\nTEST DATA SETUP")
            print("Two customers created.")
            print("Three devices created.")

            # --------------------------------------------------
            # CUSTOMER 1: PREVIOUS DEVICE HISTORY
            # --------------------------------------------------

            db.add(
                create_login(
                    "LOGIN-001",
                    "CUST-AGG-001",
                    "DEVICE-001",
                    WINDOW_7D_START - timedelta(days=1),
                    "203.0.113.10",
                    "Success",
                )
            )

            # --------------------------------------------------
            # CUSTOMER 1: RECENT LOGIN EVENTS
            # --------------------------------------------------

            db.add_all([
                create_login(
                    "LOGIN-002",
                    "CUST-AGG-001",
                    "DEVICE-002",
                    WINDOW_7D_START + timedelta(days=1),
                    "198.51.100.20",
                    "Failed",
                ),
                create_login(
                    "LOGIN-003",
                    "CUST-AGG-001",
                    "DEVICE-002",
                    WINDOW_7D_START + timedelta(days=2),
                    "198.51.100.20",
                    "Success",
                ),
                create_login(
                    "LOGIN-004",
                    "CUST-AGG-001",
                    "DEVICE-003",
                    WINDOW_7D_START + timedelta(days=3),
                    "192.0.2.30",
                    "Failed",
                ),
            ])

            # --------------------------------------------------
            # CUSTOMER 1: TRANSACTIONS
            # --------------------------------------------------

            db.add_all([
                # Recent transaction 1.
                create_transaction(
                    "TX-001",
                    "CUST-AGG-001",
                    "DEVICE-003",
                    WINDOW_7D_START + timedelta(days=1),
                    "100000.00",
                    "Success",
                ),
                # Recent transaction 2.
                create_transaction(
                    "TX-002",
                    "CUST-AGG-001",
                    "DEVICE-002",
                    WINDOW_7D_START + timedelta(days=2),
                    "200000.00",
                    "Failed",
                ),
                # Older transaction, still inside 30-day window.
                create_transaction(
                    "TX-003",
                    "CUST-AGG-001",
                    "DEVICE-001",
                    WINDOW_30D_START + timedelta(days=5),
                    "300000.00",
                    "Pending",
                ),
            ])

            db.commit()

            print("Four login events created.")
            print("Three transactions created.")

            context = (
                FeatureEngineeringService.create_feature_context(AS_OF)
            )

            # --------------------------------------------------
            # TEST 1: AGGREGATE ALL REQUIRED FEATURES
            # --------------------------------------------------

            print("\nTEST 1: AGGREGATE ALL REQUIRED FEATURES")

            result = FeatureAggregationService.calculate_features(
                db,
                "CUST-AGG-001",
                context,
            )

            features = result["features"]
            statuses = result["feature_status"]

            expected_feature_names = {
                "transaction_count_7d",
                "transaction_count_30d",
                "average_transaction_amount_30d",
                "max_transaction_amount_30d",
                "failed_login_count_7d",
                "distinct_devices_30d",
                "new_device_count_7d",
                "distinct_ip_count_30d",
            }

            assert set(features) == expected_feature_names
            assert set(statuses) == expected_feature_names

            print(f"Total features: {len(features)}")
            print("All eight required features are present.")

            # --------------------------------------------------
            # TEST 2: TRANSACTION FEATURES
            # --------------------------------------------------

            print("\nTEST 2: TRANSACTION FEATURES")

            assert features["transaction_count_7d"] == 2
            assert features["transaction_count_30d"] == 3
            assert float(
                features["average_transaction_amount_30d"]
            ) == 200000.0
            assert float(
                features["max_transaction_amount_30d"]
            ) == 300000.0

            print("Transaction count 7d: 2")
            print("Transaction count 30d: 3")
            print("Average transaction amount 30d: 200000")
            print("Maximum transaction amount 30d: 300000")

            # --------------------------------------------------
            # TEST 3: LOGIN FEATURES
            # --------------------------------------------------

            print("\nTEST 3: LOGIN FEATURES")

            assert features["failed_login_count_7d"] == 2

            print("Failed login count 7d: 2")

            # --------------------------------------------------
            # TEST 4: DEVICE AND IP FEATURES
            # --------------------------------------------------

            print("\nTEST 4: DEVICE AND IP FEATURES")

            assert features["distinct_devices_30d"] == 3
            assert features["distinct_ip_count_30d"] == 3

            print("Distinct devices 30d: 3")
            print("Distinct IP count 30d: 3")

            # --------------------------------------------------
            # TEST 5: NEW DEVICE FEATURE
            # --------------------------------------------------

            print("\nTEST 5: NEW DEVICE FEATURE")

            assert features["new_device_count_7d"] == 2

            print("New device count 7d: 2")

            # --------------------------------------------------
            # TEST 6: FEATURE STATUS
            # --------------------------------------------------

            print("\nTEST 6: FEATURE STATUS")

            assert all(
                status == "complete"
                for status in statuses.values()
            )

            print("All feature statuses are complete.")

            # --------------------------------------------------
            # TEST 7: CUSTOMER WITHOUT ACTIVITY
            # --------------------------------------------------

            print("\nTEST 7: CUSTOMER WITHOUT ACTIVITY")

            empty_result = FeatureAggregationService.calculate_features(
                db,
                "CUST-AGG-002",
                context,
            )

            assert set(empty_result["features"]) == expected_feature_names

            assert (
                empty_result["features"]["transaction_count_7d"] == 0
            )
            assert (
                empty_result["features"]["failed_login_count_7d"] == 0
            )
            assert (
                empty_result["features"]["distinct_devices_30d"] == 0
            )
            assert (
                empty_result["features"]["new_device_count_7d"] == 0
            )
            assert (
                empty_result["features"]["distinct_ip_count_30d"] == 0
            )

            print("Customer without activity handled correctly.")
            print("Zero values and feature statuses preserved.")

            # --------------------------------------------------
            # TEST 8: UNKNOWN CUSTOMER
            # --------------------------------------------------

            print("\nTEST 8: UNKNOWN CUSTOMER")

            try:
                FeatureAggregationService.calculate_features(
                    db,
                    "CUST-UNKNOWN",
                    context,
                )
                raise AssertionError("Unknown customer should be rejected.")
            except ValueError:
                print("Unknown customer correctly rejected.")

            # --------------------------------------------------
            # TEST 9: FEATURE METADATA
            # --------------------------------------------------

            print("\nTEST 9: FEATURE METADATA")

            assert result["customer_id"] == "CUST-AGG-001"
            assert result["as_of"] == AS_OF
            assert (
                result["feature_pipeline_version"]
                == context["feature_pipeline_version"]
            )

            print("Customer ID verified.")
            print("as_of verified.")
            print("Pipeline version verified.")

            print("\nALL FEATURE AGGREGATION TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
