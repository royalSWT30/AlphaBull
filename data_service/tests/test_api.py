import os


os.environ["DATA_MODE"] = "offline"

from fastapi.testclient import TestClient

from app.main import app


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_companies_and_snapshot():
    with TestClient(app) as client:
        companies = client.get("/v1/companies").json()["data"]
        assert len(companies) >= 3
        assert {"300750.SZ", "600519.SH", "688981.SH"}.issubset(
            {company["symbol"] for company in companies}
        )

        response = client.get("/v1/companies/300750.SZ/research-snapshot")
        assert response.status_code == 200
        snapshot = response.json()
        assert snapshot["company"]["name"] == "宁德时代"
        assert snapshot["prices"]
        assert snapshot["financials"]
        assert snapshot["evidence"]


def test_filters_and_not_found():
    with TestClient(app) as client:
        response = client.get(
            "/v1/companies/600519.SH/financials",
            params={"start_year": 2024, "metrics": "revenue,gross_margin"},
        )
        assert response.status_code == 200
        assert response.json()["count"] == 2
        assert client.get("/v1/companies/000000.SZ").status_code == 404


def test_offline_sync_contract():
    with TestClient(app) as client:
        response = client.post(
            "/v1/admin/sync",
            json={
                "symbols": ["300750.SZ"],
                "datasets": ["prices"],
                "start_date": "2025-01-01",
                "end_date": "2025-01-31",
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "skipped"


def test_source_status_distinguishes_real_and_demo_rows():
    with TestClient(app) as client:
        response = client.get("/v1/sources/status")
        assert response.status_code == 200
        datasets = response.json()["datasets"]
        assert datasets
        assert all("real_count" in dataset and "demo_count" in dataset for dataset in datasets)
