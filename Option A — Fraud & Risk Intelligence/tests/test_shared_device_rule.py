
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import CustomerProfile, Device, LoginEvent, Transaction

from app.risk_scoring.shared_device_rule import SharedDeviceRule
from app.risk_scoring.transaction_spike_rule import TransactionSpikeRule
from app.risk_scoring.failed_login_rule import FailedLoginRule
from app.risk_scoring.new_device_rule import NewDeviceRule
from app.risk_scoring.unusual_transaction_amount_rule import (
    UnusualTransactionAmountRule,
)


AS_OF = datetime(2026, 10, 31, 17, 0, tzinfo=timezone.utc)
CUSTOMER_ID = "CUST_TARGET"
DEVICE_ID = "DEV_SHARED"

BEHAVIOR_RULES = [
    TransactionSpikeRule,
    FailedLoginRule,
    NewDeviceRule,
    UnusualTransactionAmountRule,
]

BEHAVIOR_CODES = [
    "TRANSACTION_SPIKE",
    "REPEATED_FAILED_LOGINS",
    "NEW_DEVICE_ACTIVITY",
    "UNUSUAL_TRANSACTION_AMOUNT",
]


def create_customer(db, customer_id, registration_date=None):
    if registration_date is None:
        registration_date = datetime(
            2026, 8, 1, 0, 0, tzinfo=timezone.utc
        )

    customer = CustomerProfile(
        customer_id=customer_id,
        full_name=f"Customer {customer_id}",
        email=f"{customer_id.lower()}@example.com",
        phone_number="081234567890",
        registration_date=registration_date,
        account_status="Active",
        legacy_blocked=False,
    )
    db.add(customer)


def create_device(db, device_id=DEVICE_ID):
    device = Device(
        device_id=device_id,
        device_type="Smartphone",
        operating_system="Android",
        browser="Chrome",
        first_seen_at=datetime(
            2026, 8, 1, 0, 0, tzinfo=timezone.utc
        ),
    )
    db.add(device)


def create_login(
    db,
    event_id,
    customer_id,
    device_id=DEVICE_ID,
    event_timestamp=None,
):
    if event_timestamp is None:
        event_timestamp = AS_OF - timedelta(days=10)

    db.add(
        LoginEvent(
            event_id=event_id,
            customer_id=customer_id,
            device_id=device_id,
            event_timestamp=event_timestamp,
            ip_address="192.0.2.10",
            location="Bandung",
            login_status="Success",
        )
    )


def create_transaction(
    db,
    transaction_id,
    customer_id,
    device_id=DEVICE_ID,
    transaction_timestamp=None,
):
    if transaction_timestamp is None:
        transaction_timestamp = AS_OF - timedelta(days=10)

    db.add(
        Transaction(
            transaction_id=transaction_id,
            customer_id=customer_id,
            device_id=device_id,
            transaction_timestamp=transaction_timestamp,
            amount=Decimal("100000.00"),
            transaction_type="Transfer",
            transaction_status="Success",
            merchant_id="MERCHANT001",
        )
    )


def reset_database(db):
    db.query(LoginEvent).delete()
    db.query(Transaction).delete()
    db.query(Device).delete()
    db.query(CustomerProfile).delete()
    db.commit()


def setup_shared_device_data(db, other_customer_count=3):
    reset_database(db)

    create_customer(db, CUSTOMER_ID)
    create_device(db)

    create_login(
        db,
        "LOGIN_TARGET",
        CUSTOMER_ID,
    )

    for index in range(1, other_customer_count + 1):
        customer_id = f"CUST_OTHER_{index}"
        create_customer(db, customer_id)

        create_login(
            db,
            f"LOGIN_OTHER_{index}",
            customer_id,
        )

    db.commit()


def create_snapshot(customer_id=CUSTOMER_ID, as_of=AS_OF):
    return {
        "customer_id": customer_id,
        "as_of": as_of,
        "feature_pipeline_version": "feature_pipeline_v1.0",
        "features": {},
        "feature_status": {},
    }


def create_behavior_result(rule_code, status):
    return {
        "rule_code": rule_code,
        "status": status,
        "weight": 25,
        "reason_code": rule_code if status == "triggered" else None,
        "as_of": AS_OF,
        "evidence": {},
    }


def mock_behavior_rules(stack, statuses):
    for rule_class, rule_code in zip(BEHAVIOR_RULES, BEHAVIOR_CODES):
        stack.enter_context(
            patch.object(
                rule_class,
                "evaluate",
                return_value=create_behavior_result(
                    rule_code,
                    statuses[rule_code],
                ),
            )
        )


def evaluate_with_statuses(db, statuses, as_of=AS_OF, customer_id=CUSTOMER_ID):
    snapshot = create_snapshot(customer_id, as_of)

    with ExitStack() as stack:
        mock_behavior_rules(stack, statuses)

        return SharedDeviceRule.evaluate(
            db=db,
            customer_id=customer_id,
            feature_snapshot=snapshot,
            as_of=as_of,
        )


def run_tests():
    print("STARTING SHARED DEVICE RULE TEST")
    print("=" * 65)

    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as db:
        print("\nTEST DATA SETUP")
        setup_shared_device_data(db)
        print("One target customer and three other customers created.")
        print("One shared device created.")

        all_not_triggered = {
            code: "not_triggered"
            for code in BEHAVIOR_CODES
        }

        one_behavior_triggered = {
            **all_not_triggered,
            "TRANSACTION_SPIKE": "triggered",
        }

        print("\nTEST 1: SHARED DEVICE WITH BEHAVIOR INDICATOR")
        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )
        assert result["status"] == "triggered"
        assert len(result["evidence"]["shared_devices"]) == 1
        assert result["evidence"]["shared_devices"][0][
            "other_customer_count"
        ] == 3
        print("Three other customers and one triggered behavior rule detected.")
        print(f"Rule status: {result['status']}")

        print("\nTEST 2: NO BEHAVIOR INDICATOR")
        result = evaluate_with_statuses(
            db,
            all_not_triggered,
        )
        assert result["status"] == "not_triggered"
        print("Shared device alone did not trigger the rule.")

        print("\nTEST 3: ONLY TWO OTHER CUSTOMERS")
        setup_shared_device_data(db, other_customer_count=2)
        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )
        assert result["status"] == "not_triggered"
        assert result["evidence"]["shared_devices"] == []
        print("Two other customers did not meet the minimum threshold.")

        print("\nTEST 4: THREE OTHER CUSTOMERS")
        setup_shared_device_data(db, other_customer_count=3)
        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )
        assert result["status"] == "triggered"
        print("Three other distinct customers met the threshold.")

        print("\nTEST 5: LOGIN AND TRANSACTION DEVICE ACTIVITY")
        reset_database(db)
        create_customer(db, CUSTOMER_ID)
        create_device(db)

        create_login(db, "LOGIN_TARGET", CUSTOMER_ID)
        create_login(db, "LOGIN_OTHER_1", "CUST_OTHER_1")
        create_customer(db, "CUST_OTHER_1")

        create_customer(db, "CUST_OTHER_2")
        create_transaction(
            db,
            "TX_OTHER_2",
            "CUST_OTHER_2",
        )

        create_customer(db, "CUST_OTHER_3")
        create_login(db, "LOGIN_OTHER_3", "CUST_OTHER_3")

        db.commit()

        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )
        assert result["status"] == "triggered"
        assert result["evidence"]["shared_devices"][0][
            "other_customer_count"
        ] == 3
        print("Distinct customers from login and transaction activity were combined.")

        print("\nTEST 6: TIME WINDOW BOUNDARIES")
        reset_database(db)
        create_customer(db, CUSTOMER_ID)
        create_device(db)

        window_start = AS_OF - timedelta(days=30)

        create_login(
            db,
            "LOGIN_TARGET_START",
            CUSTOMER_ID,
            event_timestamp=window_start,
        )

        for index in range(1, 4):
            customer_id = f"CUST_BOUNDARY_{index}"
            create_customer(db, customer_id)

            create_login(
                db,
                f"LOGIN_BOUNDARY_{index}",
                customer_id,
                event_timestamp=window_start,
            )

        create_customer(db, "CUST_AT_END")
        create_login(
            db,
            "LOGIN_AT_END",
            "CUST_AT_END",
            event_timestamp=AS_OF,
        )

        db.commit()

        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )
        assert result["status"] == "triggered"
        assert result["evidence"]["shared_devices"][0][
            "other_customer_count"
        ] == 3
        print("Window start included; window end excluded.")

        print("\nTEST 7: INSUFFICIENT DATASET COVERAGE")
        early_as_of = datetime(
            2026, 9, 10, 17, 0, tzinfo=timezone.utc
        )

        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
            as_of=early_as_of,
        )
        assert result["status"] == "insufficient_evidence"
        print("Incomplete 30-day activity coverage identified.")

        print("\nTEST 8: CUSTOMER REGISTRATION AFTER WINDOW START")
        reset_database(db)

        registration_date = (
            AS_OF - timedelta(days=30) + timedelta(days=1)
        )

        create_customer(
            db,
            CUSTOMER_ID,
            registration_date=registration_date,
        )
        create_device(db)
        db.commit()

        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )
        assert result["status"] == "insufficient_evidence"
        print("Insufficient customer history correctly identified.")

        print("\nTEST 9: INSUFFICIENT BEHAVIOR RULE EVIDENCE")
        setup_shared_device_data(db)

        insufficient_statuses = {
            code: "insufficient_evidence"
            for code in BEHAVIOR_CODES
        }

        result = evaluate_with_statuses(
            db,
            insufficient_statuses,
        )
        assert result["status"] == "insufficient_evidence"
        print("Insufficient behavior evidence correctly identified.")

        print("\nTEST 10: FEATURE SNAPSHOT CUSTOMER MISMATCH")
        snapshot = create_snapshot("CUST_WRONG")

        with ExitStack() as stack:
            mock_behavior_rules(stack, one_behavior_triggered)

            try:
                SharedDeviceRule.evaluate(
                    db,
                    CUSTOMER_ID,
                    snapshot,
                    AS_OF,
                )
                raise AssertionError("Expected customer mismatch error.")
            except ValueError as error:
                assert "customer_id mismatch" in str(error)

        print("Customer mismatch correctly rejected.")

        print("\nTEST 11: INVALID AS_OF")
        try:
            SharedDeviceRule.evaluate(
                db,
                CUSTOMER_ID,
                create_snapshot(),
                datetime(2026, 10, 31, 17, 0),
            )
            raise AssertionError("Expected naive as_of error.")
        except ValueError as error:
            assert "timezone-aware" in str(error)

        print("Naive as_of correctly rejected.")

        print("\nTEST 12: UNKNOWN CUSTOMER")
        try:
            SharedDeviceRule.evaluate(
                db,
                "CUST_UNKNOWN",
                create_snapshot("CUST_UNKNOWN"),
                AS_OF,
            )
            raise AssertionError("Expected unknown customer error.")
        except ValueError as error:
            assert "Unknown customer_id" in str(error)

        print("Unknown customer correctly rejected.")

        print("\nTEST 13: EVIDENCE VALIDATION")
        setup_shared_device_data(db)

        result = evaluate_with_statuses(
            db,
            one_behavior_triggered,
        )

        evidence = result["evidence"]

        assert result["rule_code"] == (
            "SUSPICIOUS_SHARED_DEVICE_PATTERN"
        )
        assert result["weight"] == 15
        assert result["reason_code"] == (
            "SUSPICIOUS_SHARED_DEVICE_PATTERN"
        )
        assert evidence["minimum_other_customers"] == 3
        assert evidence["triggered_behavior_rules"] == [
            "TRANSACTION_SPIKE"
        ]
        assert evidence["shared_devices"][0]["device_id"] == DEVICE_ID
        assert evidence["shared_devices"][0]["other_customer_count"] == 3
        assert evidence["window"]["duration_days"] == 30
        assert evidence["window"]["interval"] == "[start, end)"
        print("Rule code, weight, reason code, device, count, and window verified.")

    engine.dispose()

    print("\nALL SHARED DEVICE RULE TESTS PASSED")


if __name__ == "__main__":
    run_tests()
