
import re

from app.schemas.obligation import ObligationSchema
from app.services.document_loader import (
    DocumentSection,
    LoadedDocument,
)


REQUIREMENT_PATTERNS = [
    re.compile(r"\bmust\b", re.IGNORECASE),
    re.compile(r"\bshall\b", re.IGNORECASE),
    re.compile(r"\bis required to\b", re.IGNORECASE),
    re.compile(r"\bare required to\b", re.IGNORECASE),
]

PROHIBITION_PATTERNS = [
    re.compile(r"\bmust not\b", re.IGNORECASE),
    re.compile(r"\bshall not\b", re.IGNORECASE),
    re.compile(r"\bmay not\b", re.IGNORECASE),
]

GUIDANCE_PATTERNS = [
    re.compile(r"\bshould\b", re.IGNORECASE),
    re.compile(r"\bare encouraged to\b", re.IGNORECASE),
    re.compile(r"\bis encouraged to\b", re.IGNORECASE),
    re.compile(r"\brecommended\b", re.IGNORECASE),
]

DEADLINE_PATTERNS = [
    re.compile(
        r"\bat least once every\s+[^,.;]+?(?=\s+to\b|[,.;]|$)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bonce every\s+[^,.;]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bno later than\s+[^,.;]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bwithin\s+[^,.;]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfor a minimum period of\s+[^,.;]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfor at least\s+[^,.;]+",
        re.IGNORECASE,
    ),
]


def split_into_sentences(text: str) -> list[tuple[str, int]]:
    """
    Split section content into sentences.

    The numbered Markdown heading at the beginning of a section
    is excluded from sentence processing.

    Returns:
        A list of (sentence, relative_start_offset) tuples.
    """

    body_start = 0

    # Skip the first line if it is a numbered Markdown heading.
    first_line_end = text.find("\n")

    if first_line_end != -1:
        first_line = text[:first_line_end]

        if re.match(
            r"^\s*#{1,6}\s+\d+(?:\.\d+)*\s+",
            first_line,
        ):
            body_start = first_line_end + 1

    body = text[body_start:]
    sentences = []

    sentence_pattern = re.compile(
        r"[^.!?]+(?:[.!?]+|$)",
        re.MULTILINE,
    )

    for match in sentence_pattern.finditer(body):
        raw_sentence = match.group(0)

        leading_whitespace = len(raw_sentence) - len(
            raw_sentence.lstrip()
        )

        sentence = raw_sentence.strip()

        if not sentence:
            continue

        relative_start = (
            body_start + match.start() + leading_whitespace
        )

        sentences.append((sentence, relative_start))

    return sentences


def classify_obligation(sentence: str) -> str | None:
    """
    Classify a sentence as a requirement or prohibition.
    """

    if any(
        pattern.search(sentence)
        for pattern in PROHIBITION_PATTERNS
    ):
        return "prohibition"

    if any(
        pattern.search(sentence)
        for pattern in REQUIREMENT_PATTERNS
    ):
        return "requirement"

    return None


def is_guidance(sentence: str) -> bool:
    """
    Identify recommendation or guidance language.
    """

    return any(
        pattern.search(sentence)
        for pattern in GUIDANCE_PATTERNS
    )


def extract_deadline(sentence: str) -> str | None:
    """
    Extract a deadline or time-related phrase from a sentence.

    The function preserves the matched source wording and does
    not calculate or interpret actual calendar dates.
    """

    for pattern in DEADLINE_PATTERNS:
        match = pattern.search(sentence)

        if match:
            return match.group(0).strip()

    return None


def extract_section_obligations(
    document: LoadedDocument,
    section: DocumentSection,
) -> list[ObligationSchema]:
    """
    Extract obligations from one document section.
    """

    obligations = []

    for sentence, relative_offset in split_into_sentences(
        section.text
    ):
        if is_guidance(sentence):
            continue

        obligation_type = classify_obligation(sentence)

        if obligation_type is None:
            continue

        source_start = (
            section.start_offset + relative_offset
        )

        source_end = source_start + len(sentence)

        obligation = ObligationSchema(
            document_id=document.metadata["DOCUMENT_ID"],
            section_ref=section.section_ref,
            obligation_type=obligation_type,
            wording=sentence,
            deadline=extract_deadline(sentence),
            confidence=0.90,
            uncertainty=None,
            source_start_offset=source_start,
            source_end_offset=source_end,
        )

        obligations.append(obligation)

    return obligations


def extract_document_obligations(
    document: LoadedDocument,
) -> list[ObligationSchema]:
    """
    Extract obligations from every numbered section.
    """

    obligations = []

    for section in document.sections:
        obligations.extend(
            extract_section_obligations(document, section)
        )

    return obligations


def extract_all_obligations(
    documents: list[LoadedDocument],
) -> list[ObligationSchema]:
    """
    Extract obligations from multiple loaded documents.
    """

    all_obligations = []

    for document in documents:
        all_obligations.extend(
            extract_document_obligations(document)
        )

    return all_obligations
