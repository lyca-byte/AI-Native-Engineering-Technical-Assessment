
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile, Device, LoginEvent
from app.risk_scoring.failed_login_rule import FailedLoginRule


UTC = timezone.utc

AS_OF = datetime(2026, 10, 31, 17, 0, 0, tzinfo=UTC)

CUSTOMER_ID = "CUST-FAILED-001"
DEVICE_ID = "DEVICE-FAILED-001"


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
        full_name="Failed Login Test Customer",
        email=f"{customer_id.lower()}@example.com",
        phone_number="081234567890",
        registration_date=registration_date,
        account_status="Active",
        legacy_blocked=False,
    )


def create_device():
    return Device(
        device_id=DEVICE_ID,
        device_type="Smartphone",
        operating_system="Android",
        browser="Chrome",
        first_seen_at=datetime(
            2026, 8, 1, 17, 0, 0, tzinfo=UTC
        ),
    )


def create_login_event(
    event_id,
    timestamp,
    status="Failed",
    customer_id=CUSTOMER_ID,
):
    return LoginEvent(
        event_id=event_id,
        customer_id=customer_id,
        device_id=DEVICE_ID,
        event_timestamp=timestamp,
        ip_address="192.0.2.10",
        location="Bandung",
        login_status=status,
    )


def create_feature_snapshot(
    failed_count_7d=0,
    feature_status="complete",
    as_of=AS_OF,
    customer_id=CUSTOMER_ID,
):
    return {
        "customer_id": customer_id,
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "features": {
            "failed_login_count_7d": failed_count_7d,
        },
        "feature_status": {
            "failed_login_count_7d": feature_status,
        },
    }


def clear_login_events(db):
    db.query(LoginEvent).delete()
    db.commit()


def add_login_events(db, events):
    db.add_all(events)
    db.commit()


def run_tests():
    print("STARTING FAILED LOGIN RULE TEST")
    print("=" * 65)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_failed_login.db"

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
            db.add(create_device())
            db.add(
                create_customer(
                    customer_id="CUST-NEW-001",
                    registration_date=datetime(
                        2026, 10, 31, 10, 0, 0, tzinfo=UTC
                    ),
                )
            )
            db.commit()

            window = FailedLoginRule.create_window(AS_OF)

            print("\nTEST DATA SETUP")
            print("Two customers created.")
            print("One device created.")

            print("\nTEST 1: THREE FAILED LOGINS")

            clear_login_events(db)

            add_login_events(
                db,
                [
                    create_login_event(
                        f"FAILED-{index}",
                        window["start"] + timedelta(hours=index + 1),
                        "Failed",
                    )
                    for index in range(3)
                ],
            )

            result = FailedLoginRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(failed_count_7d=3),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["reason_code"] == "REPEATED_FAILED_LOGINS"
            assert result["weight"] == 25

            print("Three failed logins correctly triggered the rule.")
            print(f"Rule status: {result['status']}")

            print("\nTEST 2: BELOW MINIMUM THRESHOLD")

            clear_login_events(db)

            add_login_events(
                db,
                [
                    create_login_event(
                        f"LOW-{index}",
                        window["start"] + timedelta(hours=index + 1),
                    )
                    for index in range(2)
                ],
            )

            result = FailedLoginRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(failed_count_7d=2),
                AS_OF,
            )

            assert result["status"] == "not_triggered"

            print("Two failed logins did not trigger the rule.")

            print("\nTEST 3: SUCCESS LOGIN EXCLUSION")

            clear_login_events(db)

            statuses = [
                "Failed",
                "Success",
                "Failed",
                "Success",
                "Failed",
            ]

            add_login_events(
                db,
                [
                    create_login_event(
                        f"STATUS-{index}",
                        window["start"] + timedelta(hours=index + 1),
                        status,
                    )
                    for index, status in enumerate(statuses)
                ],
            )

            result = FailedLoginRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(failed_count_7d=3),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["evidence"]["failed_login_count_24h"] == 3

            print("Success logins excluded from failed login count.")

            print("\nTEST 4: TIME WINDOW BOUNDARIES")

            clear_login_events(db)

            add_login_events(
                db,
                [
                    create_login_event(
                        "BOUNDARY-START",
                        window["start"],
                    ),
                    create_login_event(
                        "BOUNDARY-END",
                        AS_OF,
                    ),
                    create_login_event(
                        "BOUNDARY-INSIDE",
                        window["start"] + timedelta(hours=1),
                    ),
                ],
            )

            count = FailedLoginRule.count_failed_logins(
                db,
                CUSTOMER_ID,
                window["start"],
                window["end"],
            )

            assert count == 2

            print("Window start is included.")
            print("Window end is excluded.")
            print("Events inside the window are counted.")

            print("\nTEST 5: INSUFFICIENT FEATURE HISTORY")

            result = FailedLoginRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    failed_count_7d=None,
                    feature_status="insufficient_history",
                ),
                AS_OF,
            )

            assert result["status"] == "insufficient_evidence"

            print("Insufficient feature history correctly identified.")

            print("\nTEST 6: INSUFFICIENT DATASET COVERAGE")

            early_as_of = datetime(
                2026, 8, 31, 18, 0, 0, tzinfo=UTC
            )

            result = FailedLoginRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    failed_count_7d=0,
                    as_of=early_as_of,
                ),
                early_as_of,
            )

            assert result["status"] == "insufficient_evidence"

            print("Incomplete 24-hour dataset coverage identified.")

            print("\nTEST 7: CUSTOMER REGISTRATION AFTER WINDOW START")

            new_customer_snapshot = create_feature_snapshot(
                failed_count_7d=0,
                customer_id="CUST-NEW-001",
            )

            result = FailedLoginRule.evaluate(
                db,
                "CUST-NEW-001",
                new_customer_snapshot,
                AS_OF,
            )

            assert result["status"] == "insufficient_evidence"

            print("Incomplete customer history correctly identified.")

            print("\nTEST 8: FEATURE AND DATABASE COUNT MISMATCH")

            try:
                FailedLoginRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(failed_count_7d=99),
                    AS_OF,
                )
                raise AssertionError("Count mismatch should be rejected.")
            except ValueError:
                print("Feature and database count mismatch rejected.")

            print("\nTEST 9: CUSTOMER AND AS_OF VALIDATION")

            try:
                FailedLoginRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(
                        customer_id="CUST-OTHER",
                    ),
                    AS_OF,
                )
                raise AssertionError("Customer mismatch should be rejected.")
            except ValueError:
                print("Customer ID mismatch correctly rejected.")

            try:
                FailedLoginRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(),
                    datetime(2026, 10, 31, 17, 0, 0),
                )
                raise AssertionError("Naive datetime should be rejected.")
            except ValueError:
                print("Naive as_of correctly rejected.")

            print("\nTEST 10: EVIDENCE VALIDATION")

            clear_login_events(db)

            add_login_events(
                db,
                [
                    create_login_event(
                        f"EVIDENCE-{index}",
                        window["start"] + timedelta(hours=index + 1),
                    )
                    for index in range(3)
                ],
            )

            result = FailedLoginRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(failed_count_7d=3),
                AS_OF,
            )

            evidence = result["evidence"]

            assert evidence["failed_login_count_24h"] == 3
            assert evidence["minimum_failed_logins"] == 3
            assert evidence["window_hours"] == 24
            assert evidence["weight"] == 25
            assert evidence["window"]["interval"] == (
                "[as_of - 24 hours, as_of)"
            )

            print("Failed login count verified.")
            print("Threshold and observation window verified.")
            print("Rule weight verified.")

            print("\nALL FAILED LOGIN RULE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
