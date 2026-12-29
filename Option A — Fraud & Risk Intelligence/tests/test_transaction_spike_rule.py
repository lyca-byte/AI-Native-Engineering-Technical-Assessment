
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile, Device, Transaction
from app.risk_scoring.transaction_spike_rule import TransactionSpikeRule


UTC = timezone.utc

AS_OF = datetime(2026, 10, 31, 17, 0, 0, tzinfo=UTC)

CUSTOMER_ID = "CUST-SPIKE-001"
DEVICE_ID = "DEVICE-SPIKE-001"


def create_customer():
    return CustomerProfile(
        customer_id=CUSTOMER_ID,
        full_name="Spike Test Customer",
        email="spike@example.com",
        phone_number="081234567890",
        registration_date=datetime(
            2026, 8, 1, 17, 0, 0, tzinfo=UTC
        ),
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


def create_transaction(transaction_id, timestamp, status="Success"):
    return Transaction(
        transaction_id=transaction_id,
        customer_id=CUSTOMER_ID,
        device_id=DEVICE_ID,
        transaction_timestamp=timestamp,
        amount=100000,
        transaction_type="Transfer",
        transaction_status=status,
        merchant_id="MERCHANT-001",
    )


def create_feature_snapshot(
    recent_count=5,
    feature_status="complete",
    as_of=AS_OF,
):
    return {
        "customer_id": CUSTOMER_ID,
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "features": {
            "transaction_count_7d": recent_count,
        },
        "feature_status": {
            "transaction_count_7d": feature_status,
        },
    }


def add_transactions(db, prefix, start_time, count, status="Success"):
    for index in range(count):
        timestamp = start_time + timedelta(hours=index)

        db.add(
            create_transaction(
                transaction_id=f"{prefix}-{index}",
                timestamp=timestamp,
                status=status,
            )
        )

    db.commit()


def run_tests():
    print("STARTING TRANSACTION SPIKE RULE TEST")
    print("=" * 65)

    with tempfile.TemporaryDirectory() as temp_dir:
        database_path = Path(temp_dir) / "test_transaction_spike.db"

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
            db.commit()

            windows = TransactionSpikeRule.create_windows(AS_OF)
            recent_start = windows["recent"]["start"]
            baseline_start = windows["baseline"]["start"]

            print("\nTEST DATA SETUP")
            print("One customer created.")
            print("One device created.")

            print("\nTEST 1: TRANSACTION SPIKE DETECTION")

            add_transactions(
                db,
                "RECENT",
                recent_start + timedelta(hours=1),
                5,
            )

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(recent_count=5),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["reason_code"] == "TRANSACTION_SPIKE"
            assert result["weight"] == 25

            print("Five recent transactions correctly triggered the rule.")
            print(f"Risk rule status: {result['status']}")

            print("\nTEST 2: MINIMUM TRANSACTION THRESHOLD")

            db.query(Transaction).delete()
            db.commit()

            add_transactions(
                db,
                "RECENT-LOW",
                recent_start + timedelta(hours=1),
                4,
            )

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(recent_count=4),
                AS_OF,
            )

            assert result["status"] == "not_triggered"

            print("Four recent transactions did not trigger the rule.")

            print("\nTEST 3: BASELINE COMPARISON")

            db.query(Transaction).delete()
            db.commit()

            add_transactions(
                db,
                "BASELINE",
                baseline_start + timedelta(hours=1),
                30,
            )

            add_transactions(
                db,
                "RECENT-BASELINE",
                recent_start + timedelta(hours=1),
                5,
            )

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(recent_count=5),
                AS_OF,
            )

            assert result["status"] == "not_triggered"
            assert result["evidence"]["baseline_transaction_count"] == 30
            assert result["evidence"]["expected_transaction_count"] == 7.0

            print("Baseline transaction count: 30")
            print("Expected recent transaction count: 7.0")
            print("Recent activity correctly did not trigger the rule.")

            print("\nTEST 4: TRANSACTION STATUS INCLUSION")

            db.query(Transaction).delete()
            db.commit()

            statuses = ["Success", "Failed", "Pending", "Success", "Failed"]

            for index, status in enumerate(statuses):
                db.add(
                    create_transaction(
                        transaction_id=f"STATUS-{index}",
                        timestamp=recent_start + timedelta(hours=index + 1),
                        status=status,
                    )
                )

            db.commit()

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(recent_count=5),
                AS_OF,
            )

            assert result["status"] == "triggered"
            assert result["evidence"]["recent_transaction_count"] == 5

            print("Success, Failed, and Pending transactions counted.")

            print("\nTEST 5: TIME WINDOW BOUNDARIES")

            db.query(Transaction).delete()
            db.commit()

            db.add(
                create_transaction(
                    "BOUNDARY-START",
                    recent_start,
                )
            )

            db.add(
                create_transaction(
                    "BOUNDARY-END",
                    AS_OF,
                )
            )

            db.add(
                create_transaction(
                    "BOUNDARY-INSIDE",
                    recent_start + timedelta(days=1),
                )
            )

            db.commit()

            count = TransactionSpikeRule.count_transactions(
                db,
                CUSTOMER_ID,
                recent_start,
                AS_OF,
            )

            assert count == 2

            print("Window start is included.")
            print("Window end is excluded.")
            print("Events outside the window are excluded.")

            print("\nTEST 6: INSUFFICIENT RECENT HISTORY")

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    recent_count=0,
                    feature_status="insufficient_history",
                ),
                AS_OF,
            )

            assert result["status"] == "insufficient_evidence"

            print("Insufficient recent history correctly identified.")

            print("\nTEST 7: INSUFFICIENT BASELINE COVERAGE")

            early_as_of = datetime(
                2026, 9, 15, 17, 0, 0, tzinfo=UTC
            )

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(
                    recent_count=0,
                    as_of=early_as_of,
                ),
                early_as_of,
            )

            assert result["status"] == "insufficient_evidence"

            print("Incomplete baseline history correctly identified.")

            print("\nTEST 8: FEATURE AND DATABASE COUNT MISMATCH")

            try:
                TransactionSpikeRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(recent_count=99),
                    AS_OF,
                )
                raise AssertionError("Count mismatch should be rejected.")
            except ValueError:
                print("Feature and database count mismatch rejected.")

            print("\nTEST 9: AS_OF VALIDATION")

            try:
                TransactionSpikeRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    create_feature_snapshot(),
                    datetime(2026, 10, 31, 17, 0, 0),
                )
                raise AssertionError("Naive datetime should be rejected.")
            except ValueError:
                print("Naive as_of correctly rejected.")

            print("\nTEST 10: EVIDENCE VALIDATION")

            result = TransactionSpikeRule.evaluate(
                db,
                CUSTOMER_ID,
                create_feature_snapshot(recent_count=2),
                AS_OF,
            )

            assert "recent_window" in result["evidence"]
            assert "baseline_window" in result["evidence"]
            assert result["evidence"]["weight"] == 25

            print("Rule evidence and observation windows verified.")

            print("\nALL TRANSACTION SPIKE RULE TESTS PASSED")

        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    run_tests()
