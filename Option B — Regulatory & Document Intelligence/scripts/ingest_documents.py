
from pathlib import Path

import app.models
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.services.document_loader import load_documents
from app.services.document_persistence import persist_document
from app.services.obligation_extractor import (
    extract_document_obligations,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = PROJECT_ROOT / "data" / "documents"


def main():
    """
    Load, extract, and persist all compliance documents.
    """

    # Ensure all model tables exist before ingestion.
    Base.metadata.create_all(bind=engine)

    documents = load_documents(DOCUMENTS_DIR)

    total_obligations = 0

    with SessionLocal() as db:
        for loaded_document in documents:
            obligations = extract_document_obligations(
                loaded_document
            )

            persisted_document = persist_document(
                db=db,
                loaded_document=loaded_document,
                obligations=obligations,
            )

            total_obligations += len(obligations)

            print(
                f"Ingested: {persisted_document.document_id} "
                f"| Access: {persisted_document.access_level} "
                f"| Obligations: {len(obligations)}"
            )

    print("\nIngestion completed.")
    print(f"Documents processed: {len(documents)}")
    print(f"Obligations extracted: {total_obligations}")


if __name__ == "__main__":
    main()
