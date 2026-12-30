
from fastapi import APIRouter, HTTPException, status

from app.schemas.request import (
    RequestSubmission,
    RequestSubmissionResponse,
)
from app.services.request_service import (
    submit_request,
    SubmissionConflictError,
)
from app.services.employee_service import (
    EmployeeNotFoundError,
    InactiveEmployeeError,
)


router = APIRouter(
    prefix="/api/v1/requests",
    tags=["Requests"],
)


@router.post(
    "",
    response_model=RequestSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_request(
    submission: RequestSubmission,
) -> RequestSubmissionResponse:
    """
    Submit a new operational request.

    The request is validated, classified using Gemini, and
    persisted through the request service.
    """
    try:
        return submit_request(submission)

    except EmployeeNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except InactiveEmployeeError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except SubmissionConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
