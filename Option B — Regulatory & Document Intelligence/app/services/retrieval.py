
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import get_allowed_access_levels
from app.models.document import Document
from app.models.obligation import Obligation


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at",
    "be", "by", "for", "from",
    "how", "i", "in", "is", "it",
    "of", "on", "or", "the", "to",
    "what", "when", "where", "which",
    "who", "why", "with",
}


@dataclass(frozen=True)
class RetrievedObligation:
    """
    An obligation retrieved as relevant context for a question.
    """

    document_id: str
    section_ref: str
    wording: str
    deadline: str | None
    access_level: str
    source_text: str
    relevance_score: int


def tokenize(text: str) -> set[str]:
    """
    Convert text into a set of meaningful lowercase keywords.
    """

    words = re.findall(r"\b[a-zA-Z0-9]+\b", text.lower())

    return {
        word
        for word in words
        if word not in STOP_WORDS
    }


def retrieve_relevant_obligations(
    db: Session,
    role: str,
    query: str,
    limit: int = 5,
) -> list[RetrievedObligation]:
    """
    Retrieve relevant obligations using keyword matching.

    Role-based access filtering is applied in the SQL query
    before obligation content is retrieved.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must not be empty.")

    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    query_keywords = tokenize(query)

    if not query_keywords:
        return []

    allowed_levels = get_allowed_access_levels(role)

    statement = (
        select(Obligation, Document)
        .join(
            Document,
            Obligation.document_id == Document.document_id,
        )
        .where(
            Document.access_level.in_(allowed_levels)
        )
    )

    rows = db.execute(statement).all()

    results = []

    for obligation, document in rows:
        searchable_text = " ".join([
            obligation.wording,
            obligation.deadline or "",
            document.document_metadata.get("TITLE", ""),
        ])

        document_keywords = tokenize(searchable_text)

        matched_keywords = query_keywords.intersection(
            document_keywords
        )

        relevance_score = len(matched_keywords)

        if relevance_score == 0:
            continue

        source_text = document.content[
            obligation.source_start_offset:
            obligation.source_end_offset
        ]

        results.append(
            RetrievedObligation(
                document_id=document.document_id,
                section_ref=obligation.section_ref,
                wording=obligation.wording,
                deadline=obligation.deadline,
                access_level=document.access_level,
                source_text=source_text,
                relevance_score=relevance_score,
            )
        )

    results.sort(
        key=lambda item: (
            -item.relevance_score,
            item.document_id,
            item.section_ref,
        )
    )

    return results[:limit]
