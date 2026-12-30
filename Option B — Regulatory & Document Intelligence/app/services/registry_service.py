
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import get_allowed_access_levels
from app.models.document import Document
from app.models.obligation import Obligation
from app.schemas.registry import (
    RegistryDocumentResponse,
    RegistryObligationResponse,
    RegistryResponse,
)


def get_registry(
    db: Session,
    role: str,
    document_id: str | None = None,
    obligation_type: str | None = None,
) -> RegistryResponse:
    """
    Retrieve documents and obligations accessible to a role.

    Access filtering is performed in the database query before
    document metadata or obligation content is returned.
    """

    allowed_levels = get_allowed_access_levels(role)

    document_statement = (
        select(Document)
        .where(Document.access_level.in_(allowed_levels))
        .order_by(Document.document_id)
    )

    accessible_documents = list(
        db.scalars(document_statement).all()
    )

    document_lookup = {
        document.document_id: document
        for document in accessible_documents
    }

    total_documents = len(accessible_documents)

    total_obligations_statement = (
        select(Obligation)
        .join(Obligation.document)
        .where(Document.access_level.in_(allowed_levels))
    )

    total_obligations = len(
        db.scalars(total_obligations_statement).all()
    )

    obligation_statement = (
        select(Obligation)
        .join(Obligation.document)
        .options(selectinload(Obligation.document))
        .where(Document.access_level.in_(allowed_levels))
        .order_by(
            Obligation.document_id,
            Obligation.section_ref,
        )
    )

    if document_id is not None:
        if document_id not in document_lookup:
            return RegistryResponse(
                total_documents=total_documents,
                total_obligations=total_obligations,
                documents=[
                    RegistryDocumentResponse(
                        document_id=document.document_id,
                        title=document.document_metadata["TITLE"],
                        version=document.document_metadata["VERSION"],
                        effective_date=document.document_metadata[
                            "EFFECTIVE_DATE"
                        ],
                        access_level=document.access_level,
                        document_type=document.document_metadata[
                            "DOCUMENT_TYPE"
                        ],
                    )
                    for document in accessible_documents
                ],
                obligations=[],
            )

        obligation_statement = obligation_statement.where(
            Obligation.document_id == document_id
        )

    if obligation_type is not None:
        obligation_statement = obligation_statement.where(
            Obligation.obligation_type == obligation_type
        )

    accessible_obligations = list(
        db.scalars(obligation_statement).all()
    )

    document_responses = [
        RegistryDocumentResponse(
            document_id=document.document_id,
            title=document.document_metadata["TITLE"],
            version=document.document_metadata["VERSION"],
            effective_date=document.document_metadata[
                "EFFECTIVE_DATE"
            ],
            access_level=document.access_level,
            document_type=document.document_metadata[
                "DOCUMENT_TYPE"
            ],
        )
        for document in accessible_documents
    ]

    obligation_responses = [
        RegistryObligationResponse(
            id=obligation.id,
            document_id=obligation.document_id,
            document_title=obligation.document.document_metadata[
                "TITLE"
            ],
            section_ref=obligation.section_ref,
            obligation_type=obligation.obligation_type,
            wording=obligation.wording,
            deadline=obligation.deadline,
            confidence=obligation.confidence,
            uncertainty=obligation.uncertainty,
        )
        for obligation in accessible_obligations
    ]

    return RegistryResponse(
        total_documents=total_documents,
        total_obligations=total_obligations,
        documents=document_responses,
        obligations=obligation_responses,
    )
