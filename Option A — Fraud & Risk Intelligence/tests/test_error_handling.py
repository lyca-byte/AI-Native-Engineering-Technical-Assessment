
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.main import app as risklens_app


def create_error_test_app():
    """Create an isolated app using RiskLens's registered exception handler."""

    test_app = FastAPI(debug=False)

    test_app.add_exception_handler(
        Exception,
        risklens_app.exception_handlers[Exception],
    )

    @test_app.get("/test-unexpected-error")
    def trigger_unexpected_error():
        raise RuntimeError("Sensitive internal test detail")

    return test_app


def test_unexpected_error_returns_generic_response():
    """Ensure unexpected exceptions do not expose internal details to clients."""

    test_app = create_error_test_app()

    with TestClient(
        test_app,
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/test-unexpected-error")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "An unexpected internal error occurred."
    }
    assert "Sensitive internal test detail" not in response.text


def test_unexpected_error_is_logged_internally(caplog):
    """Ensure internal exception details remain available in application logs."""

    test_app = create_error_test_app()

    with caplog.at_level(logging.ERROR, logger="app.main"):
        with TestClient(
            test_app,
            raise_server_exceptions=False,
        ) as client:
            response = client.get("/test-unexpected-error")

    assert response.status_code == 500
    assert "Sensitive internal test detail" in caplog.text
    assert "Unexpected internal error" in caplog.text


def test_validation_error_does_not_expose_submitted_input():
    """Ensure HTTP 422 responses do not expose raw submitted input."""

    class TestRequest(BaseModel):
        analyst_note: str = Field(max_length=5)

    test_app = FastAPI(debug=False)

    test_app.add_exception_handler(
        Exception,
        risklens_app.exception_handlers[Exception],
    )

    from fastapi.exceptions import RequestValidationError

    test_app.add_exception_handler(
        RequestValidationError,
        risklens_app.exception_handlers[RequestValidationError],
    )

    @test_app.post("/test-validation-error")
    def trigger_validation_error(request: TestRequest):
        return {"analyst_note": request.analyst_note}

    sensitive_input = "SensitiveValue123"

    with TestClient(test_app) as client:
        response = client.post(
            "/test-validation-error",
            json={"analyst_note": sensitive_input},
        )

    assert response.status_code == 422

    response_data = response.json()
    assert response_data["detail"]

    validation_error = response_data["detail"][0]

    assert validation_error["loc"] == ["body", "analyst_note"]
    assert "msg" in validation_error
    assert "type" in validation_error

    assert "input" not in validation_error
    assert "ctx" not in validation_error
    assert sensitive_input not in response.text
