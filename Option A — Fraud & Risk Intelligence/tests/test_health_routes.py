
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.health import router


app = FastAPI()
app.include_router(router)

client = TestClient(app)


def test_api_health():
    """API health endpoint should return application status."""

    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["application"]
    assert data["version"]
