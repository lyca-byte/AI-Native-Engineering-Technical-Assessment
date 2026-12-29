
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile
from app.risk_scoring.new_device_rule import NewDeviceRule


UTC = timezone.utc

AS_OF = datetime(2026, 10, 31, 17, 0, 0, tzinfo=UTC)

CUSTOMER_ID = "CUST-DEVICE-001"


def create_customer(
    customer_id=CUSTOMER_ID,
    registration_date=None,
):
    if registration_date is None:
        registration_date = datetime(
            2026, 8, 1, 17, 0, 0, tzinfo=UTC
        )

    return CustomerProfile(
        customer_id=customer_id,
        full_name="New Device Test Customer",
        email=f"{customer_id.lower()}@example.com",
        phone_number="081234567890",
        registration_date=registration_date,
        account_status="Active",
        legacy_blocked=False,
    )


def create_feature_snapshot(
    new_device_count=0,
    feature_status="complete",
    as_of=AS_OF,
    customer_id=CUSTOMER_ID,
):
    return {
        "customer_id": customer_id,
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "features": {
            "new_device_count_7d": new_device_count,
        },
        "feature_status": {
            "new_device_count_7d": feature_status,
        },
    }


def run_tests():
    print("STARTING NEW DEVICE RULE TEST")
    print("=" * 65)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_new_device.db"

        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(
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
            db.add(create_customer())

            db.add(
                create_customer(
                    customer_id="CUST-FUTURE-001",
                    registration_date=datetime(
                        2026, 11, 1, 17, 0, 0, tzinfo=UTC
                    ),
                )
            )

            db.commit()

            print("\nTEST DATA SETUP")
            print("Two customers created.")

            print("\nTEST 1: ONE NEW DEVICE")

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(new_device_count=1),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["reason_code"] == "NEW_DEVICE_ACTIVITY"
            assert result["weight"] == 15

            print("One new device correctly triggered the rule.")

            print("\nTEST 2: MULTIPLE NEW DEVICES")

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(new_device_count=3),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["evidence"]["new_device_count_7d"] == 3

            print("Multiple new devices correctly triggered the rule.")

            print("\nTEST 3: NO NEW DEVICE")

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(new_device_count=0),
                AS_OF,
            )

            assert result["status"] == "not_triggered"
            assert result["reason_code"] is None

            print("Zero new devices did not trigger the rule.")

            print("\nTEST 4: NO ACTIVITY STATUS")

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    new_device_count=0,
                    feature_status="no_activity",
                ),
                AS_OF,
            )

            assert result["status"] == "not_triggered"
            assert result["evidence"]["feature_status"] == "no_activity"

            print("No activity with sufficient history was handled correctly.")

            print("\nTEST 5: INSUFFICIENT FEATURE HISTORY")

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    new_device_count=None,
                    feature_status="insufficient_history",
                ),
                AS_OF,
            )

            assert result["status"] == "insufficient_evidence"

            print("Insufficient history correctly identified.")

            print("\nTEST 6: INSUFFICIENT DATASET COVERAGE")

            early_as_of = datetime(
                2026, 9, 1, 12, 0, 0, tzinfo=UTC
            )

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    new_device_count=0,
                    as_of=early_as_of,
                ),
                early_as_of,
            )

            assert result["status"] == "insufficient_evidence"

            print("Incomplete 7-day dataset coverage identified.")

            print("\nTEST 7: CUSTOMER REGISTRATION AFTER AS_OF")

            try:
                NewDeviceRule.evaluate(
                    db,
                    "CUST-FUTURE-001",
                    create_feature_snapshot(
                        new_device_count=0,
                        customer_id="CUST-FUTURE-001",
                    ),
                    AS_OF,
                )
                raise AssertionError(
                    "Customer registered after as_of should be rejected."
                )
            except ValueError as error:
                assert "registration date" in str(error).lower()

            print("Customer registered after as_of correctly rejected.")

            print("\nTEST 8: UNKNOWN CUSTOMER")

            try:
                NewDeviceRule.evaluate(
                    db,
                    "CUST-UNKNOWN-001",
                    create_feature_snapshot(
                        customer_id="CUST-UNKNOWN-001",
                    ),
                    AS_OF,
                )
                raise AssertionError("Unknown customer should be rejected.")
            except ValueError as error:
                assert "Customer not found" in str(error)

            print("Unknown customer correctly rejected.")

            print("\nTEST 9: CUSTOMER AND AS_OF VALIDATION")

            try:
                NewDeviceRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(
                        customer_id="CUST-OTHER-001",
                    ),
                    AS_OF,
                )
                raise AssertionError(
                    "Customer mismatch should be rejected."
                )
            except ValueError:
                print("Customer ID mismatch correctly rejected.")

            try:
                NewDeviceRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(),
                    datetime(2026, 10, 31, 17, 0, 0),
                )
                raise AssertionError("Naive datetime should be rejected.")
            except ValueError:
                print("Naive as_of correctly rejected.")

            print("\nTEST 10: FEATURE VALUE AND EVIDENCE VALIDATION")

            invalid_values = [-1, 1.5, True]

            for invalid_value in invalid_values:
                try:
                    NewDeviceRule.evaluate(
                        db,
                        CUSTOMER_ID,
                        create_feature_snapshot(
                            new_device_count=invalid_value,
                        ),
                        AS_OF,
                    )
                    raise AssertionError(
                        f"Invalid feature value accepted: {invalid_value}"
                    )
                except ValueError:
                    pass

            result = NewDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(new_device_count=2),
                AS_OF,
            )

            evidence = result["evidence"]

            assert evidence["new_device_count_7d"] == 2
            assert evidence["minimum_new_devices"] == 1
            assert evidence["window_days"] == 7
            assert evidence["weight"] == 15
            assert evidence["window"]["interval"] == (
                "[as_of - 7 days, as_of)"
            )

            print("Invalid feature values correctly rejected.")
            print("Feature count and threshold verified.")
            print("Observation window and rule weight verified.")

            print("\nALL NEW DEVICE RULE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
