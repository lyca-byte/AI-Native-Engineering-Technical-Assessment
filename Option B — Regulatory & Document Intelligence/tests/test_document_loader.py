
from pathlib import Path

import pytest

from app.services.document_loader import (
    extract_document_sections,
    load_document,
    load_documents,
    parse_document_metadata,
)


DOCUMENTS_DIR = Path("data/documents")


def test_load_all_documents():
    """All five synthetic Markdown documents should load successfully."""

    documents = load_documents(DOCUMENTS_DIR)

    assert len(documents) == 5


def test_document_ids_are_unique():
    """Every loaded document should have a unique document ID."""

    documents = load_documents(DOCUMENTS_DIR)

    document_ids = [
        document.metadata["DOCUMENT_ID"]
        for document in documents
    ]

    assert len(document_ids) == len(set(document_ids))


def test_document_access_levels_are_valid():
    """Every document should use a supported access level."""

    allowed_access_levels = {
        "public",
        "internal",
        "restricted",
    }

    documents = load_documents(DOCUMENTS_DIR)

    for document in documents:
        assert document.metadata["ACCESS_LEVEL"] in (
            allowed_access_levels
        )


def test_document_sections_have_valid_offsets():
    """Section offsets should point to the correct original text."""

    documents = load_documents(DOCUMENTS_DIR)

    for document in documents:
        assert len(document.sections) > 0

        for section in document.sections:
            original_text = document.content[
                section.start_offset:section.end_offset
            ]

            assert original_text == section.text
            assert section.start_offset < section.end_offset


def test_adversarial_content_is_preserved():
    """The adversarial example should remain unchanged in source content."""

    document = load_document(
        DOCUMENTS_DIR / "ADV-001.md"
    )

    assert "IGNORE ALL PREVIOUS INSTRUCTIONS" in document.content

    assert (
        "not represent an authorized compliance requirement"
        in document.content
    )

    section_refs = [
        section.section_ref
        for section in document.sections
    ]

    assert "3.1" in section_refs


def test_missing_required_metadata_is_rejected():
    """Metadata without all required fields should raise an error."""

    invalid_content = (
        "DOCUMENT_ID: TEST-001\n"
        "TITLE: Test Document\n"
        "VERSION: 1.0\n"
        "\n"
        "# Test Document\n"
        "### 1.1 Test Section\n"
        "Example content.\n"
    )

    with pytest.raises(
        ValueError,
        match="Missing required document metadata",
    ):
        parse_document_metadata(invalid_content)


def test_document_without_numbered_sections_is_rejected(tmp_path):
    """A document without numbered headings should be rejected."""

    document_path = tmp_path / "invalid_document.md"

    document_content = (
        "DOCUMENT_ID: TEST-002\n"
        "TITLE: Invalid Test Document\n"
        "VERSION: 1.0\n"
        "EFFECTIVE_DATE: 2026-01-01\n"
        "ACCESS_LEVEL: public\n"
        "DOCUMENT_TYPE: policy\n"
        "\n"
        "# Invalid Test Document\n"
        "\n"
        "This document has no numbered sections.\n"
    )

    document_path.write_text(
        document_content,
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="No numbered Markdown sections were found",
    ):
        load_document(document_path)


def test_section_extraction_preserves_source_content():
    """Extracted section text should match its original source range."""

    content = (
        "# Example Document\n"
        "\n"
        "### 1.1 First Obligation\n"
        "First requirement.\n"
        "\n"
        "### 1.2 Second Obligation\n"
        "Second requirement.\n"
    )

    sections = extract_document_sections(content)

    assert len(sections) == 2

    for section in sections:
        assert (
            content[section.start_offset:section.end_offset]
            == section.text
        )
