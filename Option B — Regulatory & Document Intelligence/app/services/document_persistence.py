
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.obligation import Obligation
from app.services.document_loader import LoadedDocument
from app.schemas.obligation import ObligationSchema


def persist_document(
    db: Session,
    loaded_document: LoadedDocument,
    obligations: list[ObligationSchema],
) -> Document:
    """
    Persist one document and its extracted obligations.

    If the document already exists, its stored content and
    obligations are replaced with the latest version.

    The operation is committed as one database transaction.
    """

    document_id = loaded_document.metadata["DOCUMENT_ID"]

    # Ensure all obligations belong to this source document.
    for obligation in obligations:
        if obligation.document_id != document_id:
            raise ValueError(
                "An obligation belongs to a different document: "
                f"{obligation.document_id}"
            )

    try:
        document = db.get(Document, document_id)

        if document is None:
            document = Document(
                document_id=document_id,
            )
            db.add(document)

        document.source_filename = Path(
            loaded_document.source_path
        ).name

        document.access_level = loaded_document.metadata[
            "ACCESS_LEVEL"
        ].lower()

        document.content = loaded_document.content

        document.document_metadata = dict(
            loaded_document.metadata
        )

        # Replace previous obligations to prevent duplicates
        # when the same document is ingested again.
        document.obligations.clear()

        for item in obligations:
            document.obligations.append(
                Obligation(
                    section_ref=item.section_ref,
                    obligation_type=item.obligation_type,
                    wording=item.wording,
                    deadline=item.deadline,
                    confidence=item.confidence,
                    uncertainty=item.uncertainty,
                    source_start_offset=item.source_start_offset,
                    source_end_offset=item.source_end_offset,
                )
            )

        db.commit()
        db.refresh(document)

        return document

    except Exception:
        db.rollback()
        raise
