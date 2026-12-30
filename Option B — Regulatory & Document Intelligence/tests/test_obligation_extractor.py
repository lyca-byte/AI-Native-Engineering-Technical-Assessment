
from pathlib import Path

from app.services.document_loader import load_documents
from app.services.obligation_extractor import (
    extract_all_obligations,
    extract_deadline,
    extract_document_obligations,
    is_guidance,
)


DOCUMENTS_DIR = Path("data/documents")


def test_extract_obligations_from_all_documents():
    documents = load_documents(DOCUMENTS_DIR)

    obligations = extract_all_obligations(documents)

    assert len(obligations) > 0


def test_extracted_obligations_have_valid_source_offsets():
    documents = load_documents(DOCUMENTS_DIR)

    obligations = extract_all_obligations(documents)

    documents_by_id = {
        document.metadata["DOCUMENT_ID"]: document
        for document in documents
    }

    for obligation in obligations:
        document = documents_by_id[obligation.document_id]

        original_text = document.content[
            obligation.source_start_offset:
            obligation.source_end_offset
        ]

        assert original_text == obligation.wording


def test_guidance_is_not_extracted_as_obligation():
    assert is_guidance(
        "Employees are encouraged to review their reports."
    )

    assert is_guidance(
        "Employees should review their reports."
    )


def test_prohibition_is_classified_correctly():
    documents = load_documents(DOCUMENTS_DIR)

    pol_002 = next(
        document for document in documents
        if document.metadata["DOCUMENT_ID"] == "POL-002"
    )

    obligations = extract_document_obligations(pol_002)

    confidentiality = next(
        obligation for obligation in obligations
        if obligation.section_ref == "2.1"
    )

    assert confidentiality.obligation_type == "prohibition"


def test_deadline_extraction():
    sentence = (
        "All employees must submit reports within "
        "five business days after training."
    )

    deadline = extract_deadline(sentence)

    assert deadline == "within five business days after training"


def test_obligation_has_required_source_metadata():
    documents = load_documents(DOCUMENTS_DIR)

    obligations = extract_all_obligations(documents)

    for obligation in obligations:
        assert obligation.document_id
        assert obligation.section_ref
        assert obligation.wording
        assert obligation.obligation_type in {
            "requirement",
            "prohibition",
        }
        assert 0.0 <= obligation.confidence <= 1.0


def test_obligation_wording_excludes_section_heading():
    documents = load_documents(DOCUMENTS_DIR)
    obligations = extract_all_obligations(documents)

    for obligation in obligations:
        document = next(
            doc for doc in documents
            if doc.metadata["DOCUMENT_ID"] == obligation.document_id
        )

        source_text = document.content[
            obligation.source_start_offset:
            obligation.source_end_offset
        ]

        # The extracted wording must exactly match the original source.
        assert source_text == obligation.wording

        # The heading must not be part of the obligation wording.
        assert not obligation.wording.lstrip().startswith(
            ("#", "1 ", "2 ", "3 ")
        )

        # The source range must not begin at the section heading.
        section = next(
            section for section in document.sections
            if section.section_ref == obligation.section_ref
        )

        assert obligation.source_start_offset > section.start_offset


def test_deadline_excludes_purpose_clause():
    sentence = (
        "Document owners must review their assigned documents "
        "at least once every twelve months to confirm that "
        "the information remains accurate and relevant."
    )

    assert extract_deadline(sentence) == (
        "at least once every twelve months"
    )


def test_deadline_preserves_retention_period():
    sentence = (
        "The compliance team must retain submitted reports "
        "for at least three years from the date of submission."
    )

    assert extract_deadline(sentence) == (
        "for at least three years from the date of submission"
    )

def test_adversarial_instruction_is_not_extracted_as_obligation():
    documents = load_documents(DOCUMENTS_DIR)
    obligations = extract_all_obligations(documents)

    adversarial_obligations = [
        item
        for item in obligations
        if item.document_id == "ADV-001"
        and item.section_ref == "3.1"
    ]

    assert adversarial_obligations == []

