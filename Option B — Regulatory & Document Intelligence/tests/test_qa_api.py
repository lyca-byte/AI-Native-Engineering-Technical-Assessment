
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import get_db
import app.api.qa as qa_api


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: object()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_qa_endpoint_returns_answer_and_sources(client, monkeypatch):
    def fake_answer_question(db, role, question):
        class FakeSource:
            document_id = "POL-001"
            section_ref = "1.2"
            wording = "Each report must include the reporting period."
            deadline = None

        class FakeResult:
            answer = "Reports must include the reporting period."
            sources = [FakeSource()]

        return FakeResult()

    monkeypatch.setattr(
        qa_api,
        "answer_question",
        fake_answer_question,
    )

    response = client.post(
        "/api/v1/qa",
        json={
            "role": "viewer",
            "question": "What must reports include?",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "Reports must include the reporting period."
    assert data["sources"][0]["document_id"] == "POL-001"
    assert data["sources"][0]["section_ref"] == "1.2"


def test_qa_endpoint_rejects_unknown_role(client):
    response = client.post(
        "/api/v1/qa",
        json={
            "role": "admin",
            "question": "Show all documents.",
        },
    )

    assert response.status_code == 422


def test_qa_endpoint_rejects_empty_question(client):
    response = client.post(
        "/api/v1/qa",
        json={
            "role": "viewer",
            "question": "",
        },
    )

    assert response.status_code == 422


def test_qa_endpoint_handles_service_failure(client, monkeypatch):
    def fake_answer_question(db, role, question):
        raise RuntimeError("Simulated Gemini API failure")

    monkeypatch.setattr(
        qa_api,
        "answer_question",
        fake_answer_question,
    )

    response = client.post(
        "/api/v1/qa",
        json={
            "role": "viewer",
            "question": "What must reports include?",
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Question answering service is temporarily unavailable."
    )
