
from sqlalchemy import inspect, text

from app.database.connection import engine
from app.database.init_db import create_tables


EXPECTED_TABLES = {
    "customer_profiles",
    "devices",
    "login_events",
    "transactions",
    "reviewed_outcomes",
    "ingestion_batches",
}


def test_database_tables():
    # Create tables
    create_tables()

    inspector = inspect(engine)
    actual_tables = set(inspector.get_table_names())

    print("\nDATABASE TABLES")
    print("==============================")

    for table_name in sorted(actual_tables):
        print(table_name)

    assert EXPECTED_TABLES.issubset(actual_tables)

    print("\nTABLE COUNT:", len(actual_tables))

    # Check primary keys
    print("\nPRIMARY KEYS")
    print("==============================")

    expected_primary_keys = {
        "customer_profiles": "customer_id",
        "devices": "device_id",
        "login_events": "event_id",
        "transactions": "transaction_id",
        "reviewed_outcomes": "review_id",
        "ingestion_batches": "id",
    }

    for table_name, expected_key in expected_primary_keys.items():
        primary_key = inspector.get_pk_constraint(table_name)
        actual_keys = primary_key["constrained_columns"]

        print(f"{table_name}: {actual_keys}")

        assert actual_keys == [expected_key]

    # Check foreign keys
    print("\nFOREIGN KEYS")
    print("==============================")

    expected_foreign_keys = {
        "login_events": {
            ("customer_id", "customer_profiles", "customer_id"),
            ("device_id", "devices", "device_id"),
        },
        "transactions": {
            ("customer_id", "customer_profiles", "customer_id"),
            ("device_id", "devices", "device_id"),
        },
        "reviewed_outcomes": {
            ("customer_id", "customer_profiles", "customer_id"),
        },
    }

    for table_name, expected_fks in expected_foreign_keys.items():
        foreign_keys = inspector.get_foreign_keys(table_name)

        actual_fks = {
            (
                fk["constrained_columns"][0],
                fk["referred_table"],
                fk["referred_columns"][0],
            )
            for fk in foreign_keys
        }

        print(f"{table_name}: {actual_fks}")

        assert expected_fks == actual_fks

    # Verify SQLite foreign key enforcement
    with engine.connect() as connection:
        foreign_key_status = connection.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one()

    print("\nSQLITE FOREIGN KEY ENFORCEMENT")
    print("==============================")
    print("Foreign keys enabled:", foreign_key_status)

    assert foreign_key_status == 1

    # Verify create_tables() can safely run again
    create_tables()

    updated_tables = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES.issubset(updated_tables)

    print("\nIDEMPOTENCY CHECK")
    print("==============================")
    print("Repeated table creation: successful")

    print("\nALL DATABASE TABLE TESTS PASSED")


if __name__ == "__main__":
    test_database_tables()
