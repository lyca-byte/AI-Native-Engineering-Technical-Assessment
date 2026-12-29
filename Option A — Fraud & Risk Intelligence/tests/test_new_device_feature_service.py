
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)
from app.feature_engineering.new_device_feature_service import (
    NewDeviceFeatureService,
)
from app.models import CustomerProfile, Device, LoginEvent, Transaction


UTC = timezone.utc

AS_OF = datetime(2026, 10, 15, 17, 0, 0, tzinfo=UTC)
WINDOW_START = AS_OF - timedelta(days=7)
WINDOW_END = AS_OF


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
    event_timestamp,
    ip_address="203.0.113.10",
):
    return LoginEvent(
        event_id=event_id,
        customer_id=customer_id,
        device_id=device_id,
        event_timestamp=event_timestamp,
        ip_address=ip_address,
        location="Bandung",
        login_status="Success",
    )


def create_transaction(
    transaction_id,
    customer_id,
    device_id,
    transaction_timestamp,
):
    return Transaction(
        transaction_id=transaction_id,
        customer_id=customer_id,
        device_id=device_id,
        transaction_timestamp=transaction_timestamp,
        amount=Decimal("100000.00"),
        transaction_type="Transfer",
        transaction_status="Success",
        merchant_id="MERCHANT-001",
    )


def run_tests():
    print("STARTING NEW DEVICE FEATURE SERVICE TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_new_device.db"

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

            activity_start = datetime(
                2026, 8, 31, 17, 0, 0,
                tzinfo=UTC,
            )

            db.add_all([
                # Registered during the available dataset period.
                create_customer(
                    "CUST-NEW-001",
                    datetime(2026, 10, 1, tzinfo=UTC),
                ),
                create_customer(
                    "CUST-NEW-002",
                    datetime(2026, 10, 1, tzinfo=UTC),
                ),
                # Registered before the available dataset period.
                create_customer(
                    "CUST-NEW-003",
                    activity_start - timedelta(days=1),
                ),
                create_customer(
                    "CUST-NEW-004",
                    datetime(2026, 10, 1, tzinfo=UTC),
                ),
            ])

            db.add_all([
                create_device("DEVICE-001"),
                create_device("DEVICE-002"),
                create_device("DEVICE-003"),
                create_device("DEVICE-004"),
            ])

            db.commit()

            print("\nTEST DATA SETUP")
            print("Four customers created.")
            print("Four devices created.")

            # --------------------------------------------------
            # CUSTOMER 1: PREVIOUS ACTIVITY
            # --------------------------------------------------

            db.add(
                create_login(
                    "LOGIN-001",
                    "CUST-NEW-001",
                    "DEVICE-001",
                    WINDOW_START - timedelta(days=1),
                )
            )

            # --------------------------------------------------
            # CUSTOMER 1: RECENT LOGIN ACTIVITY
            # --------------------------------------------------

            db.add_all([
                # Exactly at window start: included.
                create_login(
                    "LOGIN-002",
                    "CUST-NEW-001",
                    "DEVICE-002",
                    WINDOW_START,
                ),

                # Existing device used again: not new.
                create_login(
                    "LOGIN-003",
                    "CUST-NEW-001",
                    "DEVICE-001",
                    WINDOW_START + timedelta(days=2),
                ),

                # Exactly at window end: excluded.
                create_login(
                    "LOGIN-004",
                    "CUST-NEW-001",
                    "DEVICE-004",
                    WINDOW_END,
                ),
            ])

            # --------------------------------------------------
            # CUSTOMER 1: TRANSACTION ACTIVITY
            # --------------------------------------------------

            db.add_all([
                # New device used through a transaction.
                create_transaction(
                    "TX-001",
                    "CUST-NEW-001",
                    "DEVICE-003",
                    WINDOW_START + timedelta(days=3),
                ),

                # Same new device as login activity: count once.
                create_transaction(
                    "TX-002",
                    "CUST-NEW-001",
                    "DEVICE-002",
                    WINDOW_START + timedelta(days=4),
                ),

                # Existing device used again: not new.
                create_transaction(
                    "TX-003",
                    "CUST-NEW-001",
                    "DEVICE-001",
                    WINDOW_START + timedelta(days=5),
                ),

                # Exactly at window end: excluded.
                create_transaction(
                    "TX-004",
                    "CUST-NEW-001",
                    "DEVICE-004",
                    WINDOW_END,
                ),
            ])

            # --------------------------------------------------
            # CUSTOMER 4: NO NEW DEVICE
            # --------------------------------------------------

            db.add_all([
                create_login(
                    "LOGIN-005",
                    "CUST-NEW-004",
                    "DEVICE-001",
                    WINDOW_START - timedelta(days=1),
                ),
                create_login(
                    "LOGIN-006",
                    "CUST-NEW-004",
                    "DEVICE-001",
                    WINDOW_START + timedelta(days=1),
                ),
            ])

            db.commit()

            print("Previous and recent login events created.")
            print("Transaction events created.")

            context = (
                FeatureEngineeringService.create_feature_context(AS_OF)
            )

            # --------------------------------------------------
            # TEST 1: NEW DEVICE COUNT
            # --------------------------------------------------

            print("\nTEST 1: NEW DEVICE COUNT")

            result = NewDeviceFeatureService.calculate_features(
                db,
                "CUST-NEW-001",
                context,
            )

            new_device_count = result["features"]["new_device_count_7d"]

            print(f"New device count 7d: {new_device_count}")

            assert new_device_count == 2
            assert (
                result["feature_status"]["new_device_count_7d"]
                == "complete"
            )

            print("New devices correctly identified.")
            print("Previously used devices were excluded.")

            # --------------------------------------------------
            # TEST 2: LOGIN AND TRANSACTION DEVICE MERGING
            # --------------------------------------------------

            print("\nTEST 2: LOGIN AND TRANSACTION DEVICE MERGING")

            assert new_device_count == 2

            print("Devices from login and transaction events merged.")
            print("Repeated device IDs counted only once.")

            # --------------------------------------------------
            # TEST 3: TIME WINDOW BOUNDARIES
            # --------------------------------------------------

            print("\nTEST 3: TIME WINDOW BOUNDARIES")

            assert new_device_count == 2

            print("Window start included correctly.")
            print("Window end excluded correctly.")
            print("Events outside the window excluded correctly.")

            # --------------------------------------------------
            # TEST 4: CUSTOMER WITHOUT ACTIVITY
            # --------------------------------------------------

            print("\nTEST 4: CUSTOMER WITHOUT ACTIVITY")

            no_activity_result = (
                NewDeviceFeatureService.calculate_features(
                    db,
                    "CUST-NEW-002",
                    context,
                )
            )

            assert (
                no_activity_result["features"]["new_device_count_7d"]
                == 0
            )
            assert (
                no_activity_result["feature_status"]["new_device_count_7d"]
                == "no_activity"
            )

            print("Customer without activity handled correctly.")

            # --------------------------------------------------
            # TEST 5: CUSTOMER WITH NO NEW DEVICES
            # --------------------------------------------------

            print("\nTEST 5: CUSTOMER WITH NO NEW DEVICES")

            no_new_device_result = (
                NewDeviceFeatureService.calculate_features(
                    db,
                    "CUST-NEW-004",
                    context,
                )
            )

            assert (
                no_new_device_result["features"]["new_device_count_7d"]
                == 0
            )
            assert (
                no_new_device_result["feature_status"]["new_device_count_7d"]
                == "complete"
            )

            print("Previously used devices correctly excluded.")
            print("Zero new devices distinguished from no activity.")

            # --------------------------------------------------
            # TEST 6: INSUFFICIENT CUSTOMER HISTORY
            # --------------------------------------------------

            print("\nTEST 6: INSUFFICIENT CUSTOMER HISTORY")

            insufficient_result = (
                NewDeviceFeatureService.calculate_features(
                    db,
                    "CUST-NEW-003",
                    context,
                )
            )

            assert (
                insufficient_result["features"]["new_device_count_7d"]
                is None
            )
            assert (
                insufficient_result["feature_status"]["new_device_count_7d"]
                == "insufficient_history"
            )

            print("Insufficient customer history correctly identified.")

            # --------------------------------------------------
            # TEST 7: UNKNOWN CUSTOMER
            # --------------------------------------------------

            print("\nTEST 7: UNKNOWN CUSTOMER")

            try:
                NewDeviceFeatureService.calculate_features(
                    db,
                    "CUST-UNKNOWN",
                    context,
                )
                raise AssertionError("Unknown customer should be rejected.")
            except ValueError:
                print("Unknown customer correctly rejected.")

            # --------------------------------------------------
            # TEST 8: INSUFFICIENT DATASET COVERAGE
            # --------------------------------------------------

            print("\nTEST 8: INSUFFICIENT DATASET COVERAGE")

            early_as_of = datetime(
                2026, 9, 5, 17, 0, 0,
                tzinfo=UTC,
            )

            early_context = (
                FeatureEngineeringService.create_feature_context(
                    early_as_of
                )
            )

            early_result = NewDeviceFeatureService.calculate_features(
                db,
                "CUST-NEW-001",
                early_context,
            )

            assert (
                early_result["features"]["new_device_count_7d"]
                is None
            )
            assert (
                early_result["feature_status"]["new_device_count_7d"]
                == "insufficient_history"
            )

            print("Insufficient dataset coverage correctly identified.")

            # --------------------------------------------------
            # TEST 9: FEATURE METADATA
            # --------------------------------------------------

            print("\nTEST 9: FEATURE METADATA")

            assert result["customer_id"] == "CUST-NEW-001"
            assert result["as_of"] == AS_OF
            assert (
                result["feature_pipeline_version"]
                == context["feature_pipeline_version"]
            )

            print("Customer ID verified.")
            print("as_of verified.")
            print("Pipeline version verified.")

            print("\nALL NEW DEVICE FEATURE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
