
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DocumentSection:
    """
    Represents one numbered section in a source document.

    Offsets use Python string indexing:
    - start_offset: inclusive
    - end_offset: exclusive
    """

    section_ref: str
    heading: str
    level: int
    start_offset: int
    end_offset: int
    text: str


@dataclass
class LoadedDocument:
    """
    Represents a Markdown document after basic ingestion.

    The original document content is preserved in `content`.
    Section offsets refer to this original content.
    """

    metadata: dict[str, str]
    content: str
    sections: list[DocumentSection]
    source_path: str


REQUIRED_METADATA = {
    "DOCUMENT_ID",
    "TITLE",
    "VERSION",
    "EFFECTIVE_DATE",
    "ACCESS_LEVEL",
    "DOCUMENT_TYPE",
}


SECTION_PATTERN = re.compile(
    r"^(#{1,6})\s+(\d+(?:\.\d+)*)\s+(.+?)\s*$",
    re.MULTILINE,
)


def parse_document_metadata(content: str) -> dict[str, str]:
    """
    Read KEY: VALUE metadata from the beginning of a document.

    Metadata must appear before the first blank line.
    """

    metadata = {}
    lines = content.splitlines()

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            break

        if ":" not in line:
            raise ValueError(
                f"Invalid metadata format at line {line_number}: {line}"
            )

        key, value = line.split(":", 1)

        key = key.strip()
        value = value.strip()

        if not key or not value:
            raise ValueError(
                f"Empty metadata key or value at line {line_number}."
            )

        if key in metadata:
            raise ValueError(
                f"Duplicate metadata key: {key}"
            )

        metadata[key] = value

    missing_keys = REQUIRED_METADATA - metadata.keys()

    if missing_keys:
        missing_list = ", ".join(sorted(missing_keys))

        raise ValueError(
            f"Missing required document metadata: {missing_list}"
        )

    return metadata


def extract_document_sections(
    content: str,
) -> list[DocumentSection]:
    """
    Extract numbered Markdown headings and their corresponding text.

    A section ends at the next numbered heading with the same
    or a higher Markdown heading level, or at the end of the document.
    """

    matches = list(SECTION_PATTERN.finditer(content))
    sections = []

    for index, match in enumerate(matches):
        heading_level = len(match.group(1))
        section_ref = match.group(2)
        heading_title = match.group(3).strip()

        start_offset = match.start()
        end_offset = len(content)

        # Find the next section at the same or a higher heading level.
        for next_match in matches[index + 1:]:
            next_heading_level = len(next_match.group(1))

            if next_heading_level <= heading_level:
                end_offset = next_match.start()
                break

        section_text = content[start_offset:end_offset]

        sections.append(
            DocumentSection(
                section_ref=section_ref,
                heading=heading_title,
                level=heading_level,
                start_offset=start_offset,
                end_offset=end_offset,
                text=section_text,
            )
        )

    if not sections:
        raise ValueError(
            "No numbered Markdown sections were found in the document."
        )

    return sections


def load_document(file_path: Path) -> LoadedDocument:
    """
    Load one Markdown document and extract its metadata and sections.
    """

    if not file_path.exists():
        raise FileNotFoundError(
            f"Document file not found: {file_path}"
        )

    if not file_path.is_file():
        raise ValueError(
            f"The provided path is not a file: {file_path}"
        )

    if file_path.suffix.lower() != ".md":
        raise ValueError(
            f"Unsupported document format: {file_path.suffix}"
        )

    # utf-8-sig supports UTF-8 files with or without a BOM.
    content = file_path.read_text(encoding="utf-8-sig")

    metadata = parse_document_metadata(content)
    sections = extract_document_sections(content)

    return LoadedDocument(
        metadata=metadata,
        content=content,
        sections=sections,
        source_path=str(file_path),
    )


def load_documents(directory: Path) -> list[LoadedDocument]:
    """
    Load all Markdown documents from a directory.

    Files are processed in alphabetical order for reproducibility.
    """

    if not directory.exists():
        raise FileNotFoundError(
            f"Document directory not found: {directory}"
        )

    if not directory.is_dir():
        raise ValueError(
            f"The provided path is not a directory: {directory}"
        )

    document_paths = sorted(directory.glob("*.md"))

    if not document_paths:
        raise ValueError(
            f"No Markdown documents found in: {directory}"
        )

    documents = [
        load_document(file_path)
        for file_path in document_paths
    ]

    return documents
