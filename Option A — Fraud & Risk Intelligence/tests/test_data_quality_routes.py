
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.data_quality import router
from app.database.connection import get_db


GENERATED_AT = datetime(
    2026, 10, 31, 17, 0, tzinfo=timezone.utc
)


@pytest.fixture
def client():
    """Create a test client with a dummy database dependency."""

    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db

    return TestClient(app)


def make_data_quality_report():
    """Build a valid data quality response for route tests."""

    return {
        "generated_at": GENERATED_AT.isoformat(),
        "totals": {
            "records_read": 5397,
            "records_accepted": 5384,
            "records_rejected": 11,
            "source_duplicates_skipped": 2,
            "records_updated": 0,
            "duplicates_skipped": 5384,
        },
        "datasets": [
            {
                "dataset_name": "customer_profiles",
                "records_read": 300,
                "records_accepted": 300,
                "records_rejected": 0,
                "source_duplicates_skipped": 0,
                "records_updated": 300,
                "duplicates_skipped": 0,
                "status": "completed",
                "last_processed_at": GENERATED_AT.isoformat(),
            }
        ],
        "quarantine_records_total": 11,
        "quarantine_sample": [],
    }


def test_get_data_quality_success(
    client,
    monkeypatch,
):
    """Endpoint should return the data quality report."""

    expected_result = make_data_quality_report()

    def mock_generate_report(db):
        return expected_result

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 200

    data = response.json()

    assert data["totals"]["records_read"] == 5397
    assert data["totals"]["records_accepted"] == 5384
    assert data["totals"]["records_rejected"] == 11
    assert data["quarantine_records_total"] == 11
    assert len(data["datasets"]) == 1


def test_get_data_quality_missing_dataset_files(
    client,
    monkeypatch,
):
    """Missing required dataset files should return HTTP 503."""

    def mock_generate_report(db):
        raise FileNotFoundError(
            "Required dataset file not found."
        )

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Required dataset files are not available."
    )


def test_get_data_quality_inconsistent_data(
    client,
    monkeypatch,
):
    """Inconsistent data should return HTTP 500."""

    def mock_generate_report(db):
        raise ValueError(
            "Data quality counts are inconsistent."
        )

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Data quality report could not be generated due to inconsistent data."
    )


def test_get_data_quality_calls_service_once(
    client,
    monkeypatch,
):
    """Endpoint should delegate report generation to the API service."""

    call_count = 0

    def mock_generate_report(db):
        nonlocal call_count
        call_count += 1
        return make_data_quality_report()

    monkeypatch.setattr(
        "app.api.routes.data_quality.DataQualityAPIService.generate_report",
        mock_generate_report,
    )

    response = client.get("/api/data-quality")

    assert response.status_code == 200
    assert call_count == 1
