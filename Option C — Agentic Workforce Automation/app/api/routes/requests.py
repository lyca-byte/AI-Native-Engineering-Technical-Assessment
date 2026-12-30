
from fastapi import APIRouter, HTTPException, Query, status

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
from app.services.audit_service import (
    get_request_audit_history,
    AuditRequestNotFoundError,
    InvalidAuditDataError,
)
from app.services.request_query_service import (
    get_request_details,
    get_execution_details,
    RequestQueryNotFoundError,
    InvalidRequestDataError,
)
from app.services.request_list_service import (
    list_requests,
    InvalidRequestListParametersError,
)
from app.services.execution_service import (
    execute_request,
    ExecutionError,
    ExecutionNotAllowedError,
    ExecutionAlreadyInProgressError,
    ExecutionReconciliationRequiredError,
    ExecutionConflictError,
)

from app.services.approval_history_service import (
    get_approval_history,
    ApprovalHistoryRequestNotFoundError,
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
    """Submit a new operational request."""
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


@router.get(
    "",
    status_code=status.HTTP_200_OK,
)
def get_requests(
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    employee_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Retrieve a filtered and paginated list of requests."""
    try:
        return list_requests(
            limit=limit,
            offset=offset,
            status=status_filter,
            employee_id=employee_id,
        )

    except InvalidRequestListParametersError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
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
    """Submit an approval or rejection decision."""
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


@router.get(
    "/{request_id}/approvals",
    status_code=status.HTTP_200_OK,
)
def get_request_approvals(
    request_id: str,
) -> dict:
    """Retrieve approval history for an operational request."""
    try:
        approvals = get_approval_history(request_id)

        return {
            "request_id": request_id,
            "count": len(approvals),
            "items": approvals,
        }

    except ApprovalHistoryRequestNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


@router.get(
    "/{request_id}",
    status_code=status.HTTP_200_OK,
)
def get_request(
    request_id: str,
) -> dict:
    """Retrieve operational request details and current status."""
    try:
        return get_request_details(request_id)

    except RequestQueryNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except InvalidRequestDataError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored request data could not be processed.",
        ) from error


@router.get(
    "/{request_id}/execution",
    status_code=status.HTTP_200_OK,
)
def get_request_execution(
    request_id: str,
) -> dict:
    """Retrieve execution status and integration response."""
    try:
        return get_execution_details(request_id)

    except RequestQueryNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except InvalidRequestDataError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored execution data could not be processed.",
        ) from error


@router.get(
    "/{request_id}/audit",
    status_code=status.HTTP_200_OK,
)
def get_request_audit(
    request_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Retrieve chronological audit history."""
    try:
        history = get_request_audit_history(
            request_id=request_id,
            limit=limit,
            offset=offset,
        )

        return {
            "request_id": request_id,
            "limit": limit,
            "offset": offset,
            "count": len(history),
            "items": history,
        }

    except AuditRequestNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except InvalidAuditDataError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored audit data could not be processed.",
        ) from error


@router.post(
    "/{request_id}/execute",
    status_code=status.HTTP_200_OK,
)
def execute_operational_request(
    request_id: str,
) -> dict:
    """
    Execute an approved operational request.

    The request is checked before execution so a missing request
    receives HTTP 404 rather than an execution conflict.
    """
    try:
        get_request_details(request_id)

        return execute_request(request_id)

    except RequestQueryNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error

    except InvalidRequestDataError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored request data could not be processed.",
        ) from error

    except (
        ExecutionNotAllowedError,
        ExecutionAlreadyInProgressError,
        ExecutionReconciliationRequiredError,
        ExecutionConflictError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    except ExecutionError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The operational integration could not complete the request.",
        ) from error
