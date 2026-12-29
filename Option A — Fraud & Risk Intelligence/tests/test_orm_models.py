
from sqlalchemy.orm import configure_mappers

from app.database.base import Base
from app.models import (
    CustomerProfile,
    Device,
    LoginEvent,
    Transaction,
    ReviewedOutcome,
    IngestionBatch,
)


print("=" * 60)
print("RISKLENS ORM MODEL TEST")
print("=" * 60)

# 1. Check model imports.
print("\n[1] MODEL IMPORTS")

models = [
    CustomerProfile,
    Device,
    LoginEvent,
    Transaction,
    ReviewedOutcome,
    IngestionBatch,
]

for model in models:
    print(
        f"{model.__name__}: "
        f"{model.__tablename__}"
    )

# 2. Check registered database tables.
print("\n[2] REGISTERED TABLES")

for table_name in Base.metadata.tables:
    print(f"- {table_name}")

print(
    f"Total tables: {len(Base.metadata.tables)}"
)

# 3. Check primary keys.
print("\n[3] PRIMARY KEYS")

for model in models:
    primary_keys = [
        column.name
        for column in model.__table__.primary_key.columns
    ]

    print(
        f"{model.__tablename__}: "
        f"{primary_keys}"
    )

# 4. Check foreign keys.
print("\n[4] FOREIGN KEYS")

for model in models:
    foreign_keys = [
        f"{column.name} -> {foreign_key.target_fullname}"
        for column in model.__table__.columns
        for foreign_key in column.foreign_keys
    ]

    print(f"{model.__tablename__}:")

    if foreign_keys:
        for foreign_key in foreign_keys:
            print(f"  - {foreign_key}")
    else:
        print("  - No foreign keys")

# 5. Configure ORM relationships.
print("\n[5] ORM RELATIONSHIPS")

configure_mappers()

print("All ORM relationships configured successfully.")

# 6. Final verification.
assert len(Base.metadata.tables) == 6

expected_tables = {
    "customer_profiles",
    "devices",
    "login_events",
    "transactions",
    "reviewed_outcomes",
    "ingestion_batches",
}

assert set(Base.metadata.tables.keys()) == expected_tables

print("\n" + "=" * 60)
print("ALL ORM MODEL TESTS PASSED")
print("=" * 60)
