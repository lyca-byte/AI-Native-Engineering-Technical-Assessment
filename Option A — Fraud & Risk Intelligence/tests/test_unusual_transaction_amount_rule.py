
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile, Device, Transaction
from app.risk_scoring.unusual_transaction_amount_rule import (
    UnusualTransactionAmountRule,
)


UTC = timezone.utc

AS_OF = datetime(2026, 10, 31, 17, 0, 0, tzinfo=UTC)

CUSTOMER_ID = "CUST-AMOUNT-001"
DEVICE_ID = "DEVICE-AMOUNT-001"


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
        full_name="Transaction Amount Test Customer",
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


def create_transaction(
    transaction_id,
    timestamp,
    amount,
    status="Success",
    customer_id=CUSTOMER_ID,
):
    return Transaction(
        transaction_id=transaction_id,
        customer_id=customer_id,
        device_id=DEVICE_ID,
        transaction_timestamp=timestamp,
        amount=Decimal(str(amount)),
        transaction_type="Transfer",
        transaction_status=status,
        merchant_id="MERCHANT-001",
    )


def clear_transactions(db):
    db.query(Transaction).delete()
    db.commit()


def add_transactions(db, transactions):
    db.add_all(transactions)
    db.commit()


def get_snapshot_values(db, customer_id=CUSTOMER_ID):
    window = UnusualTransactionAmountRule.create_window(AS_OF)

    statistics = (
        UnusualTransactionAmountRule.get_transaction_statistics(
            db,
            customer_id,
            window["start"],
            window["end"],
        )
    )

    return {
        "transaction_count_30d": statistics["transaction_count"],
        "average_transaction_amount_30d": (
            float(statistics["average_amount"])
            if statistics["average_amount"] is not None
            else 0.0
        ),
        "max_transaction_amount_30d": (
            float(statistics["maximum_amount"])
            if statistics["maximum_amount"] is not None
            else 0.0
        ),
    }


def create_feature_snapshot(
    db,
    customer_id=CUSTOMER_ID,
    as_of=AS_OF,
    feature_status="complete",
):
    return {
        "customer_id": customer_id,
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "features": get_snapshot_values(db, customer_id),
        "feature_status": {
            "transaction_count_30d": feature_status,
            "average_transaction_amount_30d": feature_status,
            "max_transaction_amount_30d": feature_status,
        },
    }


def run_tests():
    print("STARTING UNUSUAL TRANSACTION AMOUNT RULE TEST")
    print("=" * 65)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_unusual_amount.db"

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
                    customer_id="CUST-NEW-AMOUNT",
                    registration_date=datetime(
                        2026, 10, 20, 17, 0, 0, tzinfo=UTC
                    ),
                )
            )

            db.commit()

            window = UnusualTransactionAmountRule.create_window(AS_OF)

            print("\nTEST DATA SETUP")
            print("Two customers created.")
            print("One device created.")

            # TEST 1
            print("\nTEST 1: UNUSUAL TRANSACTION AMOUNT")

            clear_transactions(db)

            add_transactions(
                db,
                [
                    create_transaction(
                        "AMOUNT-001",
                        window["start"] + timedelta(days=2),
                        100000,
                    ),
                    create_transaction(
                        "AMOUNT-002",
                        window["start"] + timedelta(days=5),
                        100000,
                    ),
                    create_transaction(
                        "AMOUNT-003",
                        window["start"] + timedelta(days=8),
                        100000,
                    ),
                    create_transaction(
                        "AMOUNT-004",
                        window["start"] + timedelta(days=10),
                        1000000,
                    ),
                ],
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(db),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["reason_code"] == "UNUSUAL_TRANSACTION_AMOUNT"
            assert result["weight"] == 20

            print("Unusual transaction amount correctly triggered the rule.")
            print(f"Rule status: {result['status']}")

            # TEST 2
            print("\nTEST 2: BELOW MINIMUM TRANSACTION COUNT")

            clear_transactions(db)

            add_transactions(
                db,
                [
                    create_transaction(
                        "MIN-001",
                        window["start"] + timedelta(days=1),
                        100000,
                    ),
                    create_transaction(
                        "MIN-002",
                        window["start"] + timedelta(days=2),
                        500000,
                    ),
                ],
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(db),
                AS_OF,
            )

            assert result["status"] == "not_triggered"

            print("Two transactions did not trigger the rule.")

            # TEST 3
            print(
                "\nTEST 3: MAXIMUM AMOUNT NOT ABOVE THREE TIMES AVERAGE"
            )

            clear_transactions(db)

            add_transactions(
                db,
                [
                    create_transaction(
                        "NORMAL-001",
                        window["start"] + timedelta(days=1),
                        100000,
                    ),
                    create_transaction(
                        "NORMAL-002",
                        window["start"] + timedelta(days=2),
                        200000,
                    ),
                    create_transaction(
                        "NORMAL-003",
                        window["start"] + timedelta(days=3),
                        300000,
                    ),
                ],
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(db),
                AS_OF,
            )

            assert result["status"] == "not_triggered"

            print(
                "Maximum amount below the threshold did not trigger the rule."
            )

            # TEST 4
            print("\nTEST 4: VALID TRANSACTION STATUSES")

            clear_transactions(db)

            statuses = [
                "Success",
                "Failed",
                "Pending",
                "Success",
            ]

            amounts = [
                100000,
                100000,
                100000,
                1000000,
            ]

            add_transactions(
                db,
                [
                    create_transaction(
                        f"STATUS-{index}",
                        window["start"] + timedelta(days=index + 1),
                        amount,
                        status,
                    )
                    for index, (status, amount) in enumerate(
                        zip(statuses, amounts)
                    )
                ],
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(db),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["evidence"]["transaction_count_30d"] == 4

            print("Success, Failed, and Pending transactions were counted.")

            # TEST 5
            print("\nTEST 5: TIME WINDOW BOUNDARIES")

            clear_transactions(db)

            add_transactions(
                db,
                [
                    create_transaction(
                        "BOUNDARY-START",
                        window["start"],
                        100000,
                    ),
                    create_transaction(
                        "BOUNDARY-END",
                        AS_OF,
                        900000,
                    ),
                    create_transaction(
                        "BOUNDARY-INSIDE",
                        window["start"] + timedelta(days=1),
                        200000,
                    ),
                ],
            )

            statistics = (
                UnusualTransactionAmountRule.get_transaction_statistics(
                    db,
                    CUSTOMER_ID,
                    window["start"],
                    window["end"],
                )
            )

            assert statistics["transaction_count"] == 2

            print("Window start is included.")
            print("Window end is excluded.")

            # TEST 6
            print("\nTEST 6: INSUFFICIENT FEATURE HISTORY")

            snapshot = create_feature_snapshot(
                db,
                feature_status="insufficient_history",
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                snapshot,
                AS_OF,
            )

            assert result["status"] == "insufficient_evidence"

            print("Insufficient feature history correctly identified.")

            # TEST 7
            print("\nTEST 7: INSUFFICIENT DATASET COVERAGE")

            early_as_of = datetime(
                2026, 9, 1, 12, 0, 0, tzinfo=UTC
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    db,
                    as_of=early_as_of,
                ),
                early_as_of,
            )

            assert result["status"] == "insufficient_evidence"

            print("Incomplete 30-day dataset coverage identified.")

            # TEST 8
            print("\nTEST 8: CUSTOMER REGISTRATION AFTER WINDOW START")

            new_customer_id = "CUST-NEW-AMOUNT"

            result = UnusualTransactionAmountRule.evaluate(
                db,
                new_customer_id,
                create_feature_snapshot(
                    db,
                    customer_id=new_customer_id,
                ),
                AS_OF,
            )

            assert result["status"] == "insufficient_evidence"

            print("Insufficient customer history correctly identified.")

            # TEST 9
            print("\nTEST 9: FEATURE SNAPSHOT CONSISTENCY")

            snapshot = create_feature_snapshot(db)
            snapshot["features"]["transaction_count_30d"] = 99

            try:
                UnusualTransactionAmountRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    snapshot,
                    AS_OF,
                )
                raise AssertionError(
                    "Feature and database mismatch should be rejected."
                )
            except ValueError:
                print("Feature and database count mismatch rejected.")

            # TEST 10
            print("\nTEST 10: INVALID FEATURE VALUES")

            snapshot = create_feature_snapshot(db)
            snapshot["features"]["transaction_count_30d"] = -1

            try:
                UnusualTransactionAmountRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    snapshot,
                    AS_OF,
                )
                raise AssertionError(
                    "Negative transaction count should be rejected."
                )
            except ValueError:
                print("Negative transaction count correctly rejected.")

            snapshot = create_feature_snapshot(db)
            snapshot["features"]["average_transaction_amount_30d"] = -100

            try:
                UnusualTransactionAmountRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    snapshot,
                    AS_OF,
                )
                raise AssertionError(
                    "Negative average amount should be rejected."
                )
            except ValueError:
                print("Negative average amount correctly rejected.")

            # TEST 11
            print("\nTEST 11: CUSTOMER AND AS_OF VALIDATION")

            try:
                UnusualTransactionAmountRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(
                        db,
                        customer_id="CUST-OTHER",
                    ),
                    AS_OF,
                )
                raise AssertionError(
                    "Customer mismatch should be rejected."
                )
            except ValueError:
                print("Customer ID mismatch correctly rejected.")

            try:
                UnusualTransactionAmountRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(db),
                    datetime(2026, 10, 31, 17, 0, 0),
                )
                raise AssertionError(
                    "Naive datetime should be rejected."
                )
            except ValueError:
                print("Naive as_of correctly rejected.")

            try:
                UnusualTransactionAmountRule.evaluate(
                    db,
                    "CUST-UNKNOWN",
                    create_feature_snapshot(
                        db,
                        customer_id="CUST-UNKNOWN",
                    ),
                    AS_OF,
                )
                raise AssertionError(
                    "Unknown customer should be rejected."
                )
            except ValueError:
                print("Unknown customer correctly rejected.")

            # TEST 12
            print("\nTEST 12: EVIDENCE VALIDATION")

            clear_transactions(db)

            add_transactions(
                db,
                [
                    create_transaction(
                        "EVIDENCE-001",
                        window["start"] + timedelta(days=1),
                        100000,
                    ),
                    create_transaction(
                        "EVIDENCE-002",
                        window["start"] + timedelta(days=2),
                        100000,
                    ),
                    create_transaction(
                        "EVIDENCE-003",
                        window["start"] + timedelta(days=3),
                        100000,
                    ),
                    create_transaction(
                        "EVIDENCE-004",
                        window["start"] + timedelta(days=4),
                        1000000,
                    ),
                ],
            )

            result = UnusualTransactionAmountRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(db),
                AS_OF,
            )

            evidence = result["evidence"]

            assert result["status"] == "triggered"
            assert evidence["transaction_count_30d"] == 4
            assert evidence["positive_amount_count_30d"] == 4
            assert evidence["minimum_transactions"] == 3
            assert evidence["amount_multiplier"] == "3"
            assert evidence["weight"] == 20
            assert evidence["window"]["interval"] == (
                "[as_of - 30 days, as_of)"
            )

            print("Transaction count verified.")
            print("Average and maximum amount verified.")
            print("Threshold and observation window verified.")
            print("Rule weight verified.")

            print("\nALL UNUSUAL TRANSACTION AMOUNT RULE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
