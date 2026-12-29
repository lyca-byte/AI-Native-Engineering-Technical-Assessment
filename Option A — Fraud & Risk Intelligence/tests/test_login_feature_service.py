
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile, LoginEvent, Device

from app.feature_engineering.feature_engineering_service import (
    FeatureEngineeringService,
    FEATURE_PIPELINE_VERSION,
)

from app.feature_engineering.login_feature_service import (
    LoginFeatureService,
)


def test_login_feature_service():
    print("\nSTARTING LOGIN FEATURE SERVICE TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temporary_directory:
        database_path = (
            Path(temporary_directory) / "login_feature_test.db"
        )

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
            print("\nTEST DATA SETUP")

            wib = timezone(timedelta(hours=7))

            as_of = datetime(
                2026, 10, 31, 0, 0, 0,
                tzinfo=wib,
            )

            context = (
                FeatureEngineeringService.create_feature_context(
                    as_of
                )
            )

            window = context["windows"]["7d"]

            window_start = window["window_start"]
            window_end = window["window_end"]

            # Customer 1: Complete history with login events.
            customer_1 = CustomerProfile(
                customer_id="CUST-LOGIN-001",
                full_name="Login Test Customer 1",
                email="login1@example.com",
                phone_number="081234567801",
                registration_date=(
                    window_start - timedelta(days=30)
                ),
                account_status="Active",
                legacy_blocked=False,
            )

            # Customer 2: Complete history without login events.
            customer_2 = CustomerProfile(
                customer_id="CUST-LOGIN-002",
                full_name="Login Test Customer 2",
                email="login2@example.com",
                phone_number="081234567802",
                registration_date=(
                    window_start - timedelta(days=30)
                ),
                account_status="Active",
                legacy_blocked=False,
            )

            # Customer 3: Registered inside the 7-day window.
            customer_3 = CustomerProfile(
                customer_id="CUST-LOGIN-003",
                full_name="Login Test Customer 3",
                email="login3@example.com",
                phone_number="081234567803",
                registration_date=(
                    window_start + timedelta(days=2)
                ),
                account_status="Active",
                legacy_blocked=False,
            )

            device = Device(
                device_id="DEV-LOGIN-001",
                device_type="Smartphone",
                operating_system="Android",
                browser="Chrome",
                first_seen_at=(
                    window_start - timedelta(days=30)
                ),
            )

            db.add_all([
                customer_1,
                customer_2,
                customer_3,
                device,
            ])

            db.flush()

            # Events inside the 7-day window.
            events = [
                LoginEvent(
                    event_id="LOGIN-001",
                    customer_id="CUST-LOGIN-001",
                    device_id="DEV-LOGIN-001",
                    event_timestamp=(
                        window_start + timedelta(hours=1)
                    ),
                    ip_address="192.0.2.10",
                    location="Bandung",
                    login_status="Failed",
                ),
                LoginEvent(
                    event_id="LOGIN-002",
                    customer_id="CUST-LOGIN-001",
                    device_id="DEV-LOGIN-001",
                    event_timestamp=(
                        window_start + timedelta(days=2)
                    ),
                    ip_address="192.0.2.10",
                    location="Bandung",
                    login_status="Success",
                ),
                LoginEvent(
                    event_id="LOGIN-003",
                    customer_id="CUST-LOGIN-001",
                    device_id="DEV-LOGIN-001",
                    event_timestamp=(
                        window_end - timedelta(seconds=1)
                    ),
                    ip_address="192.0.2.10",
                    location="Bandung",
                    login_status="Failed",
                ),
                # Exactly at window_start: included.
                LoginEvent(
                    event_id="LOGIN-004",
                    customer_id="CUST-LOGIN-001",
                    device_id="DEV-LOGIN-001",
                    event_timestamp=window_start,
                    ip_address="192.0.2.10",
                    location="Bandung",
                    login_status="Failed",
                ),
                # Exactly at window_end: excluded.
                LoginEvent(
                    event_id="LOGIN-005",
                    customer_id="CUST-LOGIN-001",
                    device_id="DEV-LOGIN-001",
                    event_timestamp=window_end,
                    ip_address="192.0.2.10",
                    location="Bandung",
                    login_status="Failed",
                ),
                # Outside the window: excluded.
                LoginEvent(
                    event_id="LOGIN-006",
                    customer_id="CUST-LOGIN-001",
                    device_id="DEV-LOGIN-001",
                    event_timestamp=(
                        window_start - timedelta(seconds=1)
                    ),
                    ip_address="192.0.2.10",
                    location="Bandung",
                    login_status="Failed",
                ),
            ]

            db.add_all(events)
            db.commit()

            print("Three customers created.")
            print("One device created.")
            print("Six login events created.")

            # --------------------------------------------------
            # TEST 1: COMPLETE LOGIN HISTORY
            # --------------------------------------------------
            print("\nTEST 1: COMPLETE LOGIN HISTORY")

            result = LoginFeatureService.calculate_features(
                db,
                "CUST-LOGIN-001",
                context,
            )

            failed_count = result["features"][
                "failed_login_count_7d"
            ]

            print("Failed login count 7d:", failed_count)

            assert failed_count == 3

            assert (
                result["feature_status"]["failed_login_count_7d"]
                == "complete"
            )

            print("Failed login count calculated correctly.")

            # --------------------------------------------------
            # TEST 2: LOGIN STATUS FILTERING
            # --------------------------------------------------
            print("\nTEST 2: LOGIN STATUS FILTERING")

            # Three failed events are counted.
            # The successful event is excluded.
            assert failed_count == 3

            print("Success login was excluded from failed count.")

            # --------------------------------------------------
            # TEST 3: TIME WINDOW BOUNDARIES
            # --------------------------------------------------
            print("\nTEST 3: TIME WINDOW BOUNDARIES")

            # Window start is included.
            # Window end is excluded.
            # One event before the window is excluded.
            assert failed_count == 3

            print("Window start included correctly.")
            print("Window end excluded correctly.")
            print("Events outside the window excluded correctly.")

            # --------------------------------------------------
            # TEST 4: CUSTOMER WITHOUT LOGIN EVENTS
            # --------------------------------------------------
            print("\nTEST 4: CUSTOMER WITHOUT LOGIN EVENTS")

            no_login_result = (
                LoginFeatureService.calculate_features(
                    db,
                    "CUST-LOGIN-002",
                    context,
                )
            )

            assert (
                no_login_result["features"][
                    "failed_login_count_7d"
                ] == 0
            )

            assert (
                no_login_result["feature_status"][
                    "failed_login_count_7d"
                ] == "no_login_events"
            )

            print("Customer without login events handled correctly.")

            # --------------------------------------------------
            # TEST 5: INSUFFICIENT CUSTOMER HISTORY
            # --------------------------------------------------
            print("\nTEST 5: INSUFFICIENT CUSTOMER HISTORY")

            insufficient_result = (
                LoginFeatureService.calculate_features(
                    db,
                    "CUST-LOGIN-003",
                    context,
                )
            )

            assert (
                insufficient_result["features"][
                    "failed_login_count_7d"
                ] is None
            )

            assert (
                insufficient_result["feature_status"][
                    "failed_login_count_7d"
                ] == "insufficient_history"
            )

            print("Insufficient customer history correctly identified.")

            # --------------------------------------------------
            # TEST 6: UNKNOWN CUSTOMER
            # --------------------------------------------------
            print("\nTEST 6: UNKNOWN CUSTOMER")

            try:
                LoginFeatureService.calculate_features(
                    db,
                    "CUST-UNKNOWN",
                    context,
                )

                raise AssertionError(
                    "Unknown customer should have been rejected."
                )

            except ValueError:
                print("Unknown customer correctly rejected.")

            # --------------------------------------------------
            # TEST 7: INSUFFICIENT DATASET COVERAGE
            # --------------------------------------------------
            print("\nTEST 7: INSUFFICIENT DATASET COVERAGE")

            early_as_of = datetime(
                2026, 9, 10, 0, 0, 0,
                tzinfo=timezone.utc,
            )

            incomplete_context = (
                FeatureEngineeringService.create_feature_context(
                    early_as_of
                )
            )

            incomplete_result = (
                LoginFeatureService.calculate_features(
                    db,
                    "CUST-LOGIN-001",
                    incomplete_context,
                )
            )

            assert (
                incomplete_result["features"][
                    "failed_login_count_7d"
                ] is None
            )

            assert (
                incomplete_result["feature_status"][
                    "failed_login_count_7d"
                ] == "insufficient_history"
            )

            print("Insufficient dataset coverage correctly identified.")

            # --------------------------------------------------
            # TEST 8: FEATURE METADATA
            # --------------------------------------------------
            print("\nTEST 8: FEATURE METADATA")

            assert result["customer_id"] == "CUST-LOGIN-001"

            assert result["as_of"] == context["as_of"]

            assert (
                result["feature_pipeline_version"]
                == FEATURE_PIPELINE_VERSION
            )

            print("Customer ID verified.")
            print("as_of verified.")
            print("Pipeline version verified.")

        finally:
            db.close()
            engine.dispose()

    print("\nALL LOGIN FEATURE TESTS PASSED")


if __name__ == "__main__":
    test_login_feature_service()
