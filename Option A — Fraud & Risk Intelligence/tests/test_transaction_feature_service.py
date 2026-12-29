
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile, Device, Transaction
from app.feature_engineering.feature_engineering_service import (
    ACTIVITY_END_UTC,
    FeatureEngineeringService,
)
from app.feature_engineering.transaction_feature_service import (
    TransactionFeatureService,
)


def create_customer(customer_id, registration_date):
    return CustomerProfile(
        customer_id=customer_id,
        full_name=f"Test {customer_id}",
        email=f"{customer_id.lower()}@example.com",
        phone_number="081234567890",
        registration_date=registration_date,
        account_status="Active",
        legacy_blocked=False,
    )


def test_transaction_feature_service():
    print("\nSTARTING TRANSACTION FEATURE SERVICE TEST")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as temporary_directory:
        database_path = Path(temporary_directory) / "features_test.db"

        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(
            dbapi_connection,
            connection_record,
        ):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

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

            db.add_all([
                create_customer(
                    "CUST-OLD",
                    datetime(
                        2026, 9, 1, 0, 0,
                        tzinfo=timezone.utc,
                    ),
                ),
                create_customer(
                    "CUST-NO-TRANSACTION",
                    datetime(
                        2026, 9, 1, 0, 0,
                        tzinfo=timezone.utc,
                    ),
                ),
                create_customer(
                    "CUST-RECENT",
                    datetime(
                        2026, 10, 10, 0, 0,
                        tzinfo=timezone.utc,
                    ),
                ),
            ])

            db.add(
                Device(
                    device_id="DEV-TEST",
                    device_type="Smartphone",
                    operating_system="Android",
                    browser="Chrome",
                    first_seen_at=datetime(
                        2026, 9, 1, 0, 0,
                        tzinfo=timezone.utc,
                    ),
                )
            )

            db.flush()

            db.add_all([
                Transaction(
                    transaction_id="TRX-001",
                    customer_id="CUST-OLD",
                    device_id="DEV-TEST",
                    transaction_timestamp=datetime(
                        2026, 10, 30, 10, 0,
                        tzinfo=timezone.utc,
                    ),
                    amount=Decimal("100000.00"),
                    transaction_type="Transfer",
                    transaction_status="Success",
                    merchant_id="MERCHANT-001",
                ),
                Transaction(
                    transaction_id="TRX-002",
                    customer_id="CUST-OLD",
                    device_id="DEV-TEST",
                    transaction_timestamp=datetime(
                        2026, 10, 29, 10, 0,
                        tzinfo=timezone.utc,
                    ),
                    amount=Decimal("200000.00"),
                    transaction_type="Payment",
                    transaction_status="Failed",
                    merchant_id="MERCHANT-002",
                ),
                Transaction(
                    transaction_id="TRX-003",
                    customer_id="CUST-OLD",
                    device_id="DEV-TEST",
                    transaction_timestamp=datetime(
                        2026, 10, 20, 10, 0,
                        tzinfo=timezone.utc,
                    ),
                    amount=Decimal("300000.00"),
                    transaction_type="TopUp",
                    transaction_status="Pending",
                    merchant_id="MERCHANT-003",
                ),
            ])

            db.commit()

            print("Three customers created.")
            print("One device created.")
            print("Three transactions created.")

            # --------------------------------------------------
            # TEST 1: COMPLETE TRANSACTION HISTORY
            # --------------------------------------------------
            print("\nTEST 1: COMPLETE TRANSACTION HISTORY")

            context = (
                FeatureEngineeringService.create_feature_context(
                    ACTIVITY_END_UTC
                )
            )

            result = TransactionFeatureService.calculate_features(
                db,
                "CUST-OLD",
                context,
            )

            features = result["features"]
            statuses = result["feature_status"]

            print("Transaction count 7d:", features[
                "transaction_count_7d"
            ])

            print("Transaction count 30d:", features[
                "transaction_count_30d"
            ])

            print("Average amount 30d:", features[
                "average_transaction_amount_30d"
            ])

            print("Maximum amount 30d:", features[
                "max_transaction_amount_30d"
            ])

            assert features["transaction_count_7d"] == 2
            assert features["transaction_count_30d"] == 3

            assert Decimal(str(
                features["average_transaction_amount_30d"]
            )) == Decimal("200000.00")

            assert Decimal(str(
                features["max_transaction_amount_30d"]
            )) == Decimal("300000.00")

            assert all(
                status == "complete"
                for status in statuses.values()
            )

            print("All transaction features calculated correctly.")

            # --------------------------------------------------
            # TEST 2: TRANSACTION STATUS INCLUSION
            # --------------------------------------------------
            print("\nTEST 2: TRANSACTION STATUS INCLUSION")

            assert features["transaction_count_30d"] == 3

            print(
                "Success, Failed, and Pending transactions "
                "were all counted."
            )

            # --------------------------------------------------
            # TEST 3: CUSTOMER WITH NO TRANSACTIONS
            # --------------------------------------------------
            print("\nTEST 3: CUSTOMER WITH NO TRANSACTIONS")

            no_transaction_result = (
                TransactionFeatureService.calculate_features(
                    db,
                    "CUST-NO-TRANSACTION",
                    context,
                )
            )

            no_transaction_features = (
                no_transaction_result["features"]
            )

            no_transaction_status = (
                no_transaction_result["feature_status"]
            )

            assert no_transaction_features[
                "transaction_count_7d"
            ] == 0

            assert no_transaction_features[
                "transaction_count_30d"
            ] == 0

            assert no_transaction_features[
                "average_transaction_amount_30d"
            ] is None

            assert no_transaction_features[
                "max_transaction_amount_30d"
            ] is None

            assert (
                no_transaction_status[
                    "transaction_count_30d"
                ] == "complete"
            )

            assert (
                no_transaction_status[
                    "average_transaction_amount_30d"
                ] == "no_transactions"
            )

            print("Complete history with no transactions handled.")

            # --------------------------------------------------
            # TEST 4: CUSTOMER WITH INSUFFICIENT HISTORY
            # --------------------------------------------------
            print("\nTEST 4: CUSTOMER WITH INSUFFICIENT HISTORY")

            recent_result = (
                TransactionFeatureService.calculate_features(
                    db,
                    "CUST-RECENT",
                    context,
                )
            )

            recent_features = recent_result["features"]
            recent_status = recent_result["feature_status"]

            assert recent_features[
                "transaction_count_7d"
            ] == 0

            assert recent_status[
                "transaction_count_7d"
            ] == "complete"

            assert recent_features[
                "transaction_count_30d"
            ] is None

            assert recent_status[
                "transaction_count_30d"
            ] == "insufficient_history"

            assert recent_features[
                "average_transaction_amount_30d"
            ] is None

            print(
                "7-day history complete; "
                "30-day history correctly marked insufficient."
            )

            # --------------------------------------------------
            # TEST 5: UNKNOWN CUSTOMER
            # --------------------------------------------------
            print("\nTEST 5: UNKNOWN CUSTOMER")

            try:
                TransactionFeatureService.calculate_features(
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
            # TEST 6: FEATURE METADATA
            # --------------------------------------------------
            print("\nTEST 6: FEATURE METADATA")

            assert result["customer_id"] == "CUST-OLD"

            assert result["as_of"] == ACTIVITY_END_UTC

            assert (
                result["feature_pipeline_version"]
                == "feature_pipeline_v1.0"
            )

            print("Customer ID, as_of, and pipeline version verified.")

        finally:
            db.close()
            engine.dispose()

    print("\nALL TRANSACTION FEATURE TESTS PASSED")


if __name__ == "__main__":
    test_transaction_feature_service()
