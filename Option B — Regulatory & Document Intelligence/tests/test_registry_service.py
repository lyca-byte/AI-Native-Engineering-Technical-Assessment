
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.document import Document
from app.models.obligation import Obligation
from app.services.registry_service import get_registry


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        documents = [
            Document(
                document_id="TEST-PUBLIC",
                source_filename="public.md",
                access_level="public",
                content="Public document content.",
                document_metadata={
                    "DOCUMENT_ID": "TEST-PUBLIC",
                    "TITLE": "Public Test Document",
                    "VERSION": "1.0",
                    "EFFECTIVE_DATE": "2026-01-01",
                    "ACCESS_LEVEL": "public",
                    "DOCUMENT_TYPE": "policy",
                },
            ),
            Document(
                document_id="TEST-INTERNAL",
                source_filename="internal.md",
                access_level="internal",
                content="Internal document content.",
                document_metadata={
                    "DOCUMENT_ID": "TEST-INTERNAL",
                    "TITLE": "Internal Test Document",
                    "VERSION": "1.0",
                    "EFFECTIVE_DATE": "2026-02-01",
                    "ACCESS_LEVEL": "internal",
                    "DOCUMENT_TYPE": "policy",
                },
            ),
            Document(
                document_id="TEST-RESTRICTED",
                source_filename="restricted.md",
                access_level="restricted",
                content="Restricted document content.",
                document_metadata={
                    "DOCUMENT_ID": "TEST-RESTRICTED",
                    "TITLE": "Restricted Test Document",
                    "VERSION": "1.0",
                    "EFFECTIVE_DATE": "2026-03-01",
                    "ACCESS_LEVEL": "restricted",
                    "DOCUMENT_TYPE": "regulation",
                },
            ),
        ]

        for document in documents:
            session.add(document)

        session.flush()

        obligations = [
            Obligation(
                document_id="TEST-PUBLIC",
                section_ref="1.1",
                obligation_type="requirement",
                wording="Public requirement.",
                deadline=None,
                confidence=0.9,
                uncertainty=None,
                source_start_offset=0,
                source_end_offset=10,
            ),
            Obligation(
                document_id="TEST-PUBLIC",
                section_ref="1.2",
                obligation_type="prohibition",
                wording="Public prohibition.",
                deadline=None,
                confidence=0.9,
                uncertainty=None,
                source_start_offset=11,
                source_end_offset=20,
            ),
            Obligation(
                document_id="TEST-INTERNAL",
                section_ref="2.1",
                obligation_type="requirement",
                wording="Internal requirement.",
                deadline="within five days",
                confidence=0.9,
                uncertainty=None,
                source_start_offset=0,
                source_end_offset=10,
            ),
            Obligation(
                document_id="TEST-RESTRICTED",
                section_ref="3.1",
                obligation_type="requirement",
                wording="Restricted requirement.",
                deadline=None,
                confidence=0.9,
                uncertainty=None,
                source_start_offset=0,
                source_end_offset=10,
            ),
        ]

        session.add_all(obligations)
        session.commit()

        yield session

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_viewer_only_sees_public_documents(db_session):
    result = get_registry(db_session, "viewer")

    assert result.total_documents == 1
    assert result.total_obligations == 2

    assert {
        document.document_id
        for document in result.documents
    } == {"TEST-PUBLIC"}

    assert all(
        obligation.document_id == "TEST-PUBLIC"
        for obligation in result.obligations
    )


def test_analyst_sees_public_and_internal_documents(db_session):
    result = get_registry(db_session, "analyst")

    assert result.total_documents == 2
    assert result.total_obligations == 3

    assert {
        document.document_id
        for document in result.documents
    } == {"TEST-PUBLIC", "TEST-INTERNAL"}


def test_compliance_officer_sees_all_documents(db_session):
    result = get_registry(db_session, "compliance_officer")

    assert result.total_documents == 3
    assert result.total_obligations == 4

    assert {
        document.document_id
        for document in result.documents
    } == {
        "TEST-PUBLIC",
        "TEST-INTERNAL",
        "TEST-RESTRICTED",
    }


def test_analyst_cannot_retrieve_restricted_document(db_session):
    result = get_registry(
        db_session,
        role="analyst",
        document_id="TEST-RESTRICTED",
    )

    assert result.total_documents == 2
    assert result.total_obligations == 3

    assert result.obligations == []

    assert "TEST-RESTRICTED" not in {
        document.document_id
        for document in result.documents
    }


def test_document_filter_returns_only_matching_obligations(db_session):
    result = get_registry(
        db_session,
        role="analyst",
        document_id="TEST-INTERNAL",
    )

    assert result.total_documents == 2
    assert result.total_obligations == 3

    assert len(result.obligations) == 1
    assert result.obligations[0].document_id == "TEST-INTERNAL"


def test_obligation_type_filter_returns_only_matching_type(db_session):
    result = get_registry(
        db_session,
        role="compliance_officer",
        obligation_type="prohibition",
    )

    assert len(result.obligations) == 1
    assert result.obligations[0].obligation_type == "prohibition"
    assert result.obligations[0].document_id == "TEST-PUBLIC"


def test_combined_document_and_type_filters(db_session):
    result = get_registry(
        db_session,
        role="compliance_officer",
        document_id="TEST-PUBLIC",
        obligation_type="prohibition",
    )

    assert len(result.obligations) == 1
    assert result.obligations[0].section_ref == "1.2"


def test_unknown_role_is_rejected(db_session):
    with pytest.raises(ValueError, match="Unknown role"):
        get_registry(db_session, "unknown_role")
