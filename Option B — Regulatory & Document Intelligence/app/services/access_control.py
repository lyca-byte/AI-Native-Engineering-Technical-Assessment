
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import get_allowed_access_levels
from app.models.document import Document


def list_accessible_documents(
    db: Session,
    role: str,
) -> list[Document]:
    """
    Return only documents accessible to the specified role.

    Access filtering is performed directly in the database query.
    """

    allowed_levels = get_allowed_access_levels(role)

    statement = (
        select(Document)
        .where(Document.access_level.in_(allowed_levels))
        .order_by(Document.document_id)
    )

    return list(db.scalars(statement).all())


def get_accessible_document(
    db: Session,
    role: str,
    document_id: str,
) -> Document | None:
    """
    Return a document only if the specified role can access it.

    Returns None if the document does not exist or is not accessible.
    """

    allowed_levels = get_allowed_access_levels(role)

    statement = select(Document).where(
        Document.document_id == document_id,
        Document.access_level.in_(allowed_levels),
    )

    return db.scalar(statement)
