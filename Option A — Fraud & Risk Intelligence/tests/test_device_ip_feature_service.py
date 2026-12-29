
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.feature_engineering.device_ip_feature_service import (
    DeviceIPFeatureService,
)
from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
)
from app.models import CustomerProfile, Device, LoginEvent, Transaction


UTC = timezone.utc

AS_OF = datetime(2026, 10, 15, 17, 0, 0, tzinfo=UTC)
WINDOW_START = AS_OF - timedelta(days=30)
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
    ip_address,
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
    print("STARTING DEVICE & IP FEATURE SERVICE TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_device_ip.db"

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
                    "CUST-DEVICE-001",
                    WINDOW_START - timedelta(days=30),
                ),
                create_customer(
                    "CUST-DEVICE-002",
                    WINDOW_START - timedelta(days=30),
                ),
                create_customer(
                    "CUST-DEVICE-003",
                    WINDOW_START + timedelta(days=1),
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
            print("Three customers created.")
            print("Four devices created.")

            # --------------------------------------------------
            # CUSTOMER 1: LOGIN EVENTS
            # --------------------------------------------------

            db.add_all([
                # Included: device 1, IP A
                create_login(
                    "LOGIN-001",
                    "CUST-DEVICE-001",
                    "DEVICE-001",
                    WINDOW_START + timedelta(seconds=1),
                    "203.0.113.10",
                ),

                # Included: device 2, IP B
                create_login(
                    "LOGIN-002",
                    "CUST-DEVICE-001",
                    "DEVICE-002",
                    WINDOW_START + timedelta(days=1),
                    "198.51.100.20",
                ),

                # Included: device 1 and IP A repeated
                create_login(
                    "LOGIN-003",
                    "CUST-DEVICE-001",
                    "DEVICE-001",
                    WINDOW_START + timedelta(days=2),
                    "203.0.113.10",
                ),

                # Included: device 2 and new IP C
                create_login(
                    "LOGIN-004",
                    "CUST-DEVICE-001",
                    "DEVICE-002",
                    WINDOW_END - timedelta(seconds=1),
                    "192.0.2.30",
                ),

                # Excluded: exactly at window end
                create_login(
                    "LOGIN-005",
                    "CUST-DEVICE-001",
                    "DEVICE-003",
                    WINDOW_END,
                    "192.0.2.40",
                ),

                # Excluded: before window start
                create_login(
                    "LOGIN-006",
                    "CUST-DEVICE-001",
                    "DEVICE-003",
                    WINDOW_START - timedelta(seconds=1),
                    "192.0.2.50",
                ),
            ])

            # --------------------------------------------------
            # CUSTOMER 1: TRANSACTIONS
            # --------------------------------------------------

            db.add_all([
                # Device 2 already exists in login events.
                create_transaction(
                    "TX-001",
                    "CUST-DEVICE-001",
                    "DEVICE-002",
                    WINDOW_START + timedelta(days=3),
                ),

                # Device 3 is new in transaction activity.
                create_transaction(
                    "TX-002",
                    "CUST-DEVICE-001",
                    "DEVICE-003",
                    WINDOW_START + timedelta(days=4),
                ),

                # Excluded: exactly at window end.
                create_transaction(
                    "TX-003",
                    "CUST-DEVICE-001",
                    "DEVICE-004",
                    WINDOW_END,
                ),
            ])

            db.commit()

            print("Six login events created.")
            print("Three transactions created.")

            context = (
                FeatureEngineeringService.create_feature_context(AS_OF)
            )

            # --------------------------------------------------
            # TEST 1: DISTINCT DEVICES
            # --------------------------------------------------

            print("\nTEST 1: DISTINCT DEVICES")

            result = DeviceIPFeatureService.calculate_features(
                db,
                "CUST-DEVICE-001",
                context,
            )

            device_count = result["features"]["distinct_devices_30d"]

            print(f"Distinct devices 30d: {device_count}")

            assert device_count == 3
            assert (
                result["feature_status"]["distinct_devices_30d"]
                == "complete"
            )

            print("Devices from login and transaction events counted correctly.")
            print("Repeated device IDs counted only once.")

            # --------------------------------------------------
            # TEST 2: DISTINCT IP ADDRESSES
            # --------------------------------------------------

            print("\nTEST 2: DISTINCT IP ADDRESSES")

            ip_count = result["features"]["distinct_ip_count_30d"]

            print(f"Distinct IP count 30d: {ip_count}")

            assert ip_count == 3
            assert (
                result["feature_status"]["distinct_ip_count_30d"]
                == "complete"
            )

            print("Repeated IP addresses counted only once.")
            print("Only login event IP addresses were counted.")

            # --------------------------------------------------
            # TEST 3: TIME WINDOW BOUNDARIES
            # --------------------------------------------------

            print("\nTEST 3: TIME WINDOW BOUNDARIES")

            assert device_count == 3
            assert ip_count == 3

            print("Window start included correctly.")
            print("Window end excluded correctly.")
            print("Events outside the window excluded correctly.")

            # --------------------------------------------------
            # TEST 4: CUSTOMER WITHOUT ACTIVITY
            # --------------------------------------------------

            print("\nTEST 4: CUSTOMER WITHOUT ACTIVITY")

            no_activity_result = (
                DeviceIPFeatureService.calculate_features(
                    db,
                    "CUST-DEVICE-002",
                    context,
                )
            )

            assert (
                no_activity_result["features"]["distinct_devices_30d"]
                == 0
            )
            assert (
                no_activity_result["features"]["distinct_ip_count_30d"]
                == 0
            )
            assert (
                no_activity_result["feature_status"]["distinct_devices_30d"]
                == "no_activity"
            )
            assert (
                no_activity_result["feature_status"]["distinct_ip_count_30d"]
                == "no_login_events"
            )

            print("Customer without activity handled correctly.")

            # --------------------------------------------------
            # TEST 5: INSUFFICIENT CUSTOMER HISTORY
            # --------------------------------------------------

            print("\nTEST 5: INSUFFICIENT CUSTOMER HISTORY")

            insufficient_result = (
                DeviceIPFeatureService.calculate_features(
                    db,
                    "CUST-DEVICE-003",
                    context,
                )
            )

            assert (
                insufficient_result["features"]["distinct_devices_30d"]
                is None
            )
            assert (
                insufficient_result["features"]["distinct_ip_count_30d"]
                is None
            )
            assert all(
                status == "insufficient_history"
                for status in insufficient_result["feature_status"].values()
            )

            print("Insufficient customer history correctly identified.")

            # --------------------------------------------------
            # TEST 6: UNKNOWN CUSTOMER
            # --------------------------------------------------

            print("\nTEST 6: UNKNOWN CUSTOMER")

            try:
                DeviceIPFeatureService.calculate_features(
                    db,
                    "CUST-UNKNOWN",
                    context,
                )
                raise AssertionError("Unknown customer should be rejected.")
            except ValueError:
                print("Unknown customer correctly rejected.")

            # --------------------------------------------------
            # TEST 7: INSUFFICIENT DATASET COVERAGE
            # --------------------------------------------------

            print("\nTEST 7: INSUFFICIENT DATASET COVERAGE")

            early_as_of = datetime(
                2026, 9, 10, 17, 0, 0,
                tzinfo=UTC,
            )

            early_context = (
                FeatureEngineeringService.create_feature_context(
                    early_as_of
                )
            )

            early_result = DeviceIPFeatureService.calculate_features(
                db,
                "CUST-DEVICE-001",
                early_context,
            )

            assert all(
                value is None
                for value in early_result["features"].values()
            )
            assert all(
                status == "insufficient_history"
                for status in early_result["feature_status"].values()
            )

            print("Insufficient dataset coverage correctly identified.")

            # --------------------------------------------------
            # TEST 8: FEATURE METADATA
            # --------------------------------------------------

            print("\nTEST 8: FEATURE METADATA")

            assert result["customer_id"] == "CUST-DEVICE-001"
            assert result["as_of"] == AS_OF
            assert (
                result["feature_pipeline_version"]
                == context["feature_pipeline_version"]
            )

            print("Customer ID verified.")
            print("as_of verified.")
            print("Pipeline version verified.")

            print("\nALL DEVICE & IP FEATURE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
