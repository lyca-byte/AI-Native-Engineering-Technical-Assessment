
from sqlalchemy.orm import configure_mappers

from app.database.base import Base
from app.models import (
    CustomerProfile,
    Device,
    LoginEvent,
    Transaction,
    ReviewedOutcome,
    IngestionBatch,
    CustomerFeature,
    InvestigationReview,
)


MODELS = [
    CustomerProfile,
    Device,
    LoginEvent,
    Transaction,
    ReviewedOutcome,
    IngestionBatch,
    CustomerFeature,
    InvestigationReview,
]

EXPECTED_TABLES = {
    "customer_profiles",
    "devices",
    "login_events",
    "transactions",
    "reviewed_outcomes",
    "ingestion_batches",
    "customer_features",
    "investigation_reviews",
}


def test_all_orm_models_are_imported():
    """Memastikan seluruh delapan ORM model berhasil diimpor."""

    model_names = {
        model.__name__
        for model in MODELS
    }

    expected_model_names = {
        "CustomerProfile",
        "Device",
        "LoginEvent",
        "Transaction",
        "ReviewedOutcome",
        "IngestionBatch",
        "CustomerFeature",
        "InvestigationReview",
    }

    assert model_names == expected_model_names


def test_all_database_tables_are_registered():
    """Memastikan seluruh tabel ORM terdaftar di metadata."""

    actual_tables = set(Base.metadata.tables.keys())

    assert len(actual_tables) == 8
    assert actual_tables == EXPECTED_TABLES


def test_all_models_have_primary_keys():
    """Memastikan setiap ORM model memiliki primary key."""

    for model in MODELS:
        primary_keys = list(
            model.__table__.primary_key.columns
        )

        assert primary_keys, (
            f"{model.__name__} does not have a primary key."
        )


def test_foreign_keys_are_registered():
    """Memastikan relasi foreign key pada model terdaftar."""

    expected_foreign_keys = {
        "login_events": {"customer_id", "device_id"},
        "transactions": {"customer_id", "device_id"},
        "reviewed_outcomes": {"customer_id"},
        "customer_features": {"customer_id"},
        "investigation_reviews": {"customer_id"},
    }

    for table_name, expected_columns in expected_foreign_keys.items():
        table = Base.metadata.tables[table_name]

        actual_columns = {
            column.name
            for column in table.columns
            if column.foreign_keys
        }

        assert actual_columns == expected_columns, (
            f"Foreign key mismatch in {table_name}. "
            f"Expected {expected_columns}, got {actual_columns}."
        )


def test_orm_relationships_can_be_configured():
    """Memastikan SQLAlchemy dapat mengonfigurasi seluruh relationships."""

    configure_mappers()
