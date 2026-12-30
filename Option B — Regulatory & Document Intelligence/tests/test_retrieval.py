
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
import app.models
from app.models.document import Document
from app.models.obligation import Obligation
from app.services.retrieval import (
    retrieve_relevant_obligations,
    tokenize,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    documents = [
        {
            "document_id": "PUBLIC-001",
            "access_level": "public",
            "title": "Public Reporting Policy",
            "wording": (
                "All employees must submit monthly "
                "compliance reports."
            ),
        },
        {
            "document_id": "INTERNAL-001",
            "access_level": "internal",
            "title": "Internal Training Policy",
            "wording": (
                "All compliance personnel must complete "
                "annual regulatory training."
            ),
        },
        {
            "document_id": "RESTRICTED-001",
            "access_level": "restricted",
            "title": "Restricted Incident Policy",
            "wording": (
                "Department heads must report suspected "
                "material incidents within twenty-four hours."
            ),
        },
    ]

    with Session(engine) as session:
        for item in documents:
            content = (
                "# 1.1 Test Section\n"
                f"{item['wording']}\n"
            )

            start_offset = content.index(item["wording"])
            end_offset = start_offset + len(item["wording"])

            document = Document(
                document_id=item["document_id"],
                source_filename=f"{item['document_id']}.md",
                access_level=item["access_level"],
                content=content,
                document_metadata={
                    "TITLE": item["title"],
                },
            )

            document.obligations.append(
                Obligation(
                    section_ref="1.1",
                    obligation_type="requirement",
                    wording=item["wording"],
                    deadline=None,
                    confidence=0.90,
                    uncertainty=None,
                    source_start_offset=start_offset,
                    source_end_offset=end_offset,
                )
            )

            session.add(document)

        session.commit()

        yield session

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_tokenize_removes_stop_words():
    result = tokenize(
        "What are the reporting requirements?"
    )

    assert result == {
        "reporting",
        "requirements",
    }


def test_retrieve_matching_obligation(db_session):
    results = retrieve_relevant_obligations(
        db_session,
        role="viewer",
        query="monthly compliance reports",
    )

    assert len(results) == 1
    assert results[0].document_id == "PUBLIC-001"
    assert results[0].section_ref == "1.1"


def test_retrieval_respects_role_permissions(db_session):
    results = retrieve_relevant_obligations(
        db_session,
        role="viewer",
        query="compliance training incident reports",
    )

    document_ids = {
        item.document_id
        for item in results
    }

    assert "PUBLIC-001" in document_ids
    assert "INTERNAL-001" not in document_ids
    assert "RESTRICTED-001" not in document_ids


def test_analyst_can_retrieve_internal_document(db_session):
    results = retrieve_relevant_obligations(
        db_session,
        role="analyst",
        query="annual regulatory training",
    )

    assert len(results) == 1
    assert results[0].document_id == "INTERNAL-001"


def test_compliance_officer_can_retrieve_restricted_document(
    db_session,
):
    results = retrieve_relevant_obligations(
        db_session,
        role="compliance_officer",
        query="suspected material incidents",
    )

    assert len(results) == 1
    assert results[0].document_id == "RESTRICTED-001"


def test_retrieval_preserves_exact_source_text(db_session):
    results = retrieve_relevant_obligations(
        db_session,
        role="viewer",
        query="monthly compliance reports",
    )

    assert results[0].source_text == results[0].wording


def test_retrieval_returns_empty_for_unmatched_query(db_session):
    results = retrieve_relevant_obligations(
        db_session,
        role="viewer",
        query="quantum computing",
    )

    assert results == []


def test_empty_query_is_rejected(db_session):
    with pytest.raises(ValueError, match="must not be empty"):
        retrieve_relevant_obligations(
            db_session,
            role="viewer",
            query="   ",
        )


def test_invalid_limit_is_rejected(db_session):
    with pytest.raises(ValueError, match="greater than zero"):
        retrieve_relevant_obligations(
            db_session,
            role="viewer",
            query="compliance",
            limit=0,
        )


def test_retrieval_respects_result_limit(db_session):
    results = retrieve_relevant_obligations(
        db_session,
        role="compliance_officer",
        query="must compliance reports training incidents",
        limit=2,
    )

    assert len(results) == 2
