
from app.db.session import SessionLocal
from app.services.qa_service import answer_question


def main():
    db = SessionLocal()

    try:
        result = answer_question(
            db=db,
            role="viewer",
            question=(
                "What must employees include in their "
                "monthly compliance activity report?"
            ),
        )

        print("\nGROUNDED Q&A RESPONSE")
        print("=====================")
        print(result.answer)

        print("\nSOURCE REFERENCES")
        print("=================")

        for source in result.sources:
            print(
                f"- {source.document_id}, "
                f"Section {source.section_ref}"
            )
            print(f"  Obligation: {source.wording}")

        if result.sources:
            print("\nGROUNDED Q&A: SUCCESS")
        else:
            print("\nGROUNDED Q&A: NO EVIDENCE")

    except Exception as error:
        print("\nGROUNDED Q&A: FAILED")
        print(f"Error type: {type(error).__name__}")
        print(f"Error message: {error}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
