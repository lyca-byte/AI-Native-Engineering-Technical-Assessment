
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
import app.models
from app.models.document import Document
from app.models.obligation import Obligation
from app.schemas.obligation import ObligationSchema
from app.services.document_loader import LoadedDocument
from app.services.document_persistence import persist_document


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        yield session

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_loaded_document(
    document_id: str = "TEST-001",
    content: str = (
        "# 1.1 Reporting\n"
        "Employees must submit reports.\n"
    ),
    filename: str = "TEST-001.md",
) -> LoadedDocument:
    return LoadedDocument(
        metadata={
            "DOCUMENT_ID": document_id,
            "TITLE": "Test Document",
            "VERSION": "1.0",
            "EFFECTIVE_DATE": "2026-01-01",
            "ACCESS_LEVEL": "internal",
            "DOCUMENT_TYPE": "policy",
        },
        content=content,
        sections=[],
        source_path=str(Path("data/documents") / filename),
    )


def create_obligation(
    document_id: str = "TEST-001",
    content: str = (
        "# 1.1 Reporting\n"
        "Employees must submit reports.\n"
    ),
) -> ObligationSchema:
    wording = "Employees must submit reports."
    start_offset = content.index(wording)

    return ObligationSchema(
        document_id=document_id,
        section_ref="1.1",
        obligation_type="requirement",
        wording=wording,
        deadline=None,
        confidence=0.90,
        uncertainty=None,
        source_start_offset=start_offset,
        source_end_offset=start_offset + len(wording),
    )


def test_persist_document_and_obligation(db_session):
    loaded_document = create_loaded_document()
    obligation = create_obligation()

    result = persist_document(
        db_session,
        loaded_document,
        [obligation],
    )

    stored_document = db_session.get(
        Document,
        "TEST-001",
    )

    stored_obligations = db_session.scalars(
        select(Obligation).where(
            Obligation.document_id == "TEST-001"
        )
    ).all()

    assert result.document_id == "TEST-001"
    assert stored_document is not None
    assert stored_document.source_filename == "TEST-001.md"
    assert stored_document.access_level == "internal"
    assert stored_document.content == loaded_document.content

    assert len(stored_obligations) == 1
    assert stored_obligations[0].wording == obligation.wording
    assert stored_obligations[0].section_ref == "1.1"


def test_reingestion_replaces_existing_obligations(db_session):
    first_document = create_loaded_document()
    first_obligation = create_obligation()

    persist_document(
        db_session,
        first_document,
        [first_obligation],
    )

    updated_content = (
        "# 1.1 Reporting\n"
        "Employees must submit reports.\n"
        "Updated policy content.\n"
    )

    updated_document = create_loaded_document(
        content=updated_content,
        filename="TEST-001-updated.md",
    )

    updated_obligation = create_obligation(
        content=updated_content,
    )

    persist_document(
        db_session,
        updated_document,
        [updated_obligation],
    )

    stored_document = db_session.get(
        Document,
        "TEST-001",
    )

    stored_obligations = db_session.scalars(
        select(Obligation).where(
            Obligation.document_id == "TEST-001"
        )
    ).all()

    assert stored_document.source_filename == "TEST-001-updated.md"
    assert stored_document.content == updated_content
    assert len(stored_obligations) == 1


def test_reject_obligation_from_another_document(db_session):
    loaded_document = create_loaded_document()

    mismatched_obligation = create_obligation(
        document_id="OTHER-001",
    )

    with pytest.raises(
        ValueError,
        match="different document",
    ):
        persist_document(
            db_session,
            loaded_document,
            [mismatched_obligation],
        )

    assert db_session.get(Document, "TEST-001") is None

def test_persistence_rolls_back_when_commit_fails(
    db_session,
    monkeypatch,
):
    loaded_document = create_loaded_document()
    obligation = create_obligation()

    def simulate_commit_failure():
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(
        db_session,
        "commit",
        simulate_commit_failure,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated database failure",
    ):
        persist_document(
            db_session,
            loaded_document,
            [obligation],
        )

    assert db_session.get(Document, "TEST-001") is None
