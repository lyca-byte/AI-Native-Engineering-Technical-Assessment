
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.permissions import (
    get_allowed_access_levels,
    has_document_access,
)
from app.db.base import Base
import app.models
from app.models.document import Document
from app.services.access_control import (
    get_accessible_document,
    list_accessible_documents,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        session.add_all([
            Document(
                document_id="PUBLIC-001",
                source_filename="public.md",
                access_level="public",
                content="Public content.",
                document_metadata={},
            ),
            Document(
                document_id="INTERNAL-001",
                source_filename="internal.md",
                access_level="internal",
                content="Internal content.",
                document_metadata={},
            ),
            Document(
                document_id="RESTRICTED-001",
                source_filename="restricted.md",
                access_level="restricted",
                content="Restricted content.",
                document_metadata={},
            ),
        ])
        session.commit()

        yield session

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_role_permissions():
    assert get_allowed_access_levels("viewer") == {"public"}

    assert get_allowed_access_levels("analyst") == {
        "public",
        "internal",
    }

    assert get_allowed_access_levels("compliance_officer") == {
        "public",
        "internal",
        "restricted",
    }


def test_unknown_role_is_rejected():
    with pytest.raises(ValueError, match="Unknown role"):
        get_allowed_access_levels("administrator")


def test_document_access_check():
    assert has_document_access("viewer", "public")
    assert not has_document_access("viewer", "internal")
    assert not has_document_access("viewer", "restricted")

    assert has_document_access("analyst", "internal")
    assert not has_document_access("analyst", "restricted")

    assert has_document_access(
        "compliance_officer",
        "restricted",
    )


def test_list_accessible_documents_for_viewer(db_session):
    documents = list_accessible_documents(
        db_session,
        "viewer",
    )

    assert [document.document_id for document in documents] == [
        "PUBLIC-001",
    ]


def test_list_accessible_documents_for_analyst(db_session):
    documents = list_accessible_documents(
        db_session,
        "analyst",
    )

    assert [document.document_id for document in documents] == [
        "INTERNAL-001",
        "PUBLIC-001",
    ]


def test_list_accessible_documents_for_compliance_officer(
    db_session,
):
    documents = list_accessible_documents(
        db_session,
        "compliance_officer",
    )

    assert [document.document_id for document in documents] == [
        "INTERNAL-001",
        "PUBLIC-001",
        "RESTRICTED-001",
    ]


def test_direct_access_to_restricted_document_is_denied(
    db_session,
):
    document = get_accessible_document(
        db_session,
        "viewer",
        "RESTRICTED-001",
    )

    assert document is None


def test_direct_access_to_authorized_document_is_allowed(
    db_session,
):
    document = get_accessible_document(
        db_session,
        "analyst",
        "INTERNAL-001",
    )

    assert document is not None
    assert document.document_id == "INTERNAL-001"


def test_nonexistent_document_returns_none(db_session):
    document = get_accessible_document(
        db_session,
        "compliance_officer",
        "MISSING-001",
    )

    assert document is None
