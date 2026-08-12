import os
import tempfile
from pathlib import Path


TEST_DB = Path(tempfile.gettempdir()) / "trusted_data_service_v03_test.sqlite"
os.environ["DATA_MODE"] = "offline"
os.environ["DATA_SERVICE_DB_PATH"] = str(TEST_DB)

from fastapi.testclient import TestClient

from app.main import app
from app.providers.westock_provider import parse_markdown_tables


def test_westock_markdown_contract_parser():
    tables = parse_markdown_tables(
        """| 日期 | 开盘 | 最高 | 最低 | 收盘 | 成交量 |
|---|---:|---:|---:|---:|---:|
| 2026-08-11 | 100 | 103 | 99 | 102 | 12345 |"""
    )
    assert tables[0][0]["收盘"] == "102"


def test_unified_query_is_fully_reproducible():
    with TestClient(app) as client:
        response = client.post(
            "/v1/query",
            json={
                "symbol": "300750.SZ",
                "datasets": ["company", "prices", "evidence"],
                "as_of": "2026-08-12T15:00:00+08:00",
                "minimum_quality": 0,
            },
        )
        assert response.status_code == 200
        result = response.json()
        frozen = client.get(f"/v1/snapshots/{result['snapshot_id']}")
        assert frozen.status_code == 200
        assert frozen.json()["payload"]["symbol"] == result["symbol"]
        assert frozen.json()["payload"]["prices"] == result["prices"]
        assert frozen.json()["payload_hash"]


def test_provider_registry_and_local_audit():
    with TestClient(app) as client:
        providers = client.get("/v1/providers")
        assert providers.status_code == 200
        by_id = {item["provider_id"]: item for item in providers.json()["providers"]}
        assert "akshare" in by_id
        assert by_id["westock"]["status"] in {"available", "configuration_required"}

        audit = client.post(
            "/v1/audit/run",
            json={"symbol": "300750.SZ", "external_validation": False, "days": 30},
        )
        assert audit.status_code == 200
        assert audit.json()["local_rows_checked"] > 0


def test_feedback_alias_accepts_agent_output():
    with TestClient(app) as client:
        snapshot = client.get("/v1/research/company/300750.SZ/snapshot").json()
        response = client.post(
            "/v1/feedback/runs",
            json={"agent_name": "test_agent", "snapshot_id": snapshot["snapshot_id"]},
        )
        assert response.status_code == 200
        assert response.json()["data"]["snapshot_id"] == snapshot["snapshot_id"]
