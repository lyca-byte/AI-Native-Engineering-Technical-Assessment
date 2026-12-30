
from fastapi import APIRouter, HTTPException, status

from app.schemas.request import (
    RequestSubmission,
    RequestSubmissionResponse,
)
from app.schemas.approval import (
    ApprovalSubmission,
    ApprovalResponse,
)
from app.services.request_service import (
    submit_request,
    SubmissionConflictError,
)
from app.services.approval_service import (
    submit_approval,
    RequestNotFoundError,
    ApprovalNotAllowedError,
    DuplicateApprovalError,
    ApprovalWorkflowError,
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


@router.post(
    "/{request_id}/approvals",
    response_model=ApprovalResponse,
    status_code=status.HTTP_200_OK,
)
def approve_request(
    request_id: str,
    submission: ApprovalSubmission,
) -> ApprovalResponse:
    """
    Submit an approval or rejection decision for an operational request.

    The approval service verifies employee status, authorization,
    self-approval restrictions, duplicate decisions, and the
    remaining approval requirements.
    """
    try:
        return submit_approval(
            request_id=request_id,
            submission=submission,
        )

    except (RequestNotFoundError, EmployeeNotFoundError) as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except (
        InactiveEmployeeError,
        ApprovalNotAllowedError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        ) from error

    except (
        DuplicateApprovalError,
        ApprovalWorkflowError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
