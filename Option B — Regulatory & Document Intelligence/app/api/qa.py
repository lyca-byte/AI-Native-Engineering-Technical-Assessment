from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.qa import QARequest, QAResponseSchema
from app.services.qa_service import answer_question


router = APIRouter(
    prefix="/api/v1",
    tags=["Question Answering"],
)


@router.post("/qa", response_model=QAResponseSchema)
def ask_question(
    request: QARequest,
    db: Session = Depends(get_db),
):
    try:
        result = answer_question(
            db=db,
            role=request.role,
            question=request.question,
        )

        return QAResponseSchema(
            answer=result.answer,
            sources=[
                {
                    "document_id": source.document_id,
                    "section_ref": source.section_ref,
                    "wording": source.wording,
                    "deadline": source.deadline,
                }
                for source in result.sources
            ],
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail="Question answering service is temporarily unavailable.",
        ) from error