
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import get_db
import app.api.registry as registry_api


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: object()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def create_fake_registry():
    class FakeDocument:
        document_id = "POL-001"
        title = "Public Reporting Policy"
        version = "1.0"
        effective_date = "2026-01-01"
        access_level = "public"
        document_type = "policy"

    class FakeObligation:
        id = 1
        document_id = "POL-001"
        document_title = "Public Reporting Policy"
        section_ref = "1.1"
        obligation_type = "requirement"
        wording = "Employees must submit monthly reports."
        deadline = "no later than fifth business day"
        confidence = 0.9
        uncertainty = None

    class FakeResult:
        total_documents = 1
        total_obligations = 1
        documents = [FakeDocument()]
        obligations = [FakeObligation()]

    return FakeResult()


def test_registry_endpoint_returns_documents_and_obligations(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        registry_api,
        "get_registry",
        lambda db, role, document_id=None, obligation_type=None:
            create_fake_registry(),
    )

    response = client.get(
        "/api/v1/registry",
        params={"role": "viewer"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_documents"] == 1
    assert data["total_obligations"] == 1

    assert data["documents"][0]["document_id"] == "POL-001"
    assert data["documents"][0]["title"] == "Public Reporting Policy"

    assert data["obligations"][0]["section_ref"] == "1.1"
    assert data["obligations"][0]["obligation_type"] == "requirement"


def test_registry_endpoint_accepts_document_filter(
    client,
    monkeypatch,
):
    captured = {}

    def fake_get_registry(db, role, document_id=None, obligation_type=None):
        captured["role"] = role
        captured["document_id"] = document_id
        captured["obligation_type"] = obligation_type
        return create_fake_registry()

    monkeypatch.setattr(
        registry_api,
        "get_registry",
        fake_get_registry,
    )

    response = client.get(
        "/api/v1/registry",
        params={
            "role": "analyst",
            "document_id": "POL-001",
        },
    )

    assert response.status_code == 200
    assert captured["role"] == "analyst"
    assert captured["document_id"] == "POL-001"
    assert captured["obligation_type"] is None


def test_registry_endpoint_accepts_obligation_type_filter(
    client,
    monkeypatch,
):
    captured = {}

    def fake_get_registry(db, role, document_id=None, obligation_type=None):
        captured["obligation_type"] = obligation_type
        return create_fake_registry()

    monkeypatch.setattr(
        registry_api,
        "get_registry",
        fake_get_registry,
    )

    response = client.get(
        "/api/v1/registry",
        params={
            "role": "compliance_officer",
            "obligation_type": "prohibition",
        },
    )

    assert response.status_code == 200
    assert captured["obligation_type"] == "prohibition"


def test_registry_endpoint_rejects_unknown_role(client):
    response = client.get(
        "/api/v1/registry",
        params={"role": "admin"},
    )

    assert response.status_code == 422


def test_registry_endpoint_rejects_invalid_obligation_type(client):
    response = client.get(
        "/api/v1/registry",
        params={"obligation_type": "recommendation"},
    )

    assert response.status_code == 422
