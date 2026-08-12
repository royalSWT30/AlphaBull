import os
import tempfile
from pathlib import Path


TEST_DB = Path(tempfile.gettempdir()) / "trusted_data_service_test.sqlite"
os.environ["DATA_MODE"] = "offline"
os.environ["DATA_SERVICE_DB_PATH"] = str(TEST_DB)

from fastapi.testclient import TestClient

from app.main import app


def test_trusted_snapshot_and_status():
    with TestClient(app) as client:
        status = client.get(
            "/v1/data/status",
            params={"symbol": "300750.SZ", "datasets": "prices,financials,evidence"},
        )
        assert status.status_code == 200
        assert status.json()["ready"] is True

        response = client.get(
            "/v1/research/company/300750.SZ/snapshot",
            params={"as_of": "2026-08-12T15:00:00+08:00"},
        )
        assert response.status_code == 200
        snapshot = response.json()
        assert snapshot["snapshot_id"].startswith("snap_company_300750_SZ_")
        assert snapshot["metadata"]["is_demo"] is True
        assert snapshot["metadata"]["quality_score"] < 0.8


def test_documents_evidence_and_point_in_time_search():
    with TestClient(app) as client:
        document = {
            "document_id": "doc_test_2025",
            "symbol": "300750.SZ",
            "title": "测试年度报告",
            "document_type": "annual_report",
            "report_period": "2025-12-31",
            "published_at": "2026-03-20T18:00:00+08:00",
            "available_at": "2026-03-20T18:00:00+08:00",
            "source": "cninfo",
            "source_url": "https://example.invalid/test.pdf",
            "is_demo": True,
        }
        assert client.post("/v1/documents", json=document).status_code == 200
        chunk = {
            "evidence_id": "ev_test_cashflow",
            "document_id": "doc_test_2025",
            "symbol": "300750.SZ",
            "topic": "经营现金流",
            "section_path": "财务报告/现金流量分析",
            "content": "经营现金流变化主要来自应收项目变化。",
            "page_no": 121,
            "evidence_type": "explanation",
            "published_at": "2026-03-20T18:00:00+08:00",
            "available_at": "2026-03-20T18:00:00+08:00",
            "source": "cninfo",
            "quality_score": 0.98,
            "is_demo": True,
        }
        assert client.post("/v1/evidence/chunks", json=chunk).status_code == 200

        before = client.post(
            "/v1/evidence/search",
            json={
                "query": "经营现金流",
                "symbol": "300750.SZ",
                "available_before": "2026-03-01T00:00:00+08:00",
                "top_k": 5,
            },
        ).json()
        assert before["count"] == 0
        after = client.post(
            "/v1/evidence/search",
            json={
                "query": "经营现金流",
                "symbol": "300750.SZ",
                "available_before": "2026-04-01T00:00:00+08:00",
                "top_k": 5,
            },
        ).json()
        assert after["results"][0]["evidence_id"] == "ev_test_cashflow"


def test_experiment_registration_and_evaluation():
    with TestClient(app) as client:
        snapshot = client.get("/v1/research/company/300750.SZ/snapshot").json()
        run = client.post(
            "/v1/experiments/runs",
            json={"agent_name": "financial_quality_agent", "snapshot_id": snapshot["snapshot_id"]},
        ).json()["data"]
        signal = client.post(
            "/v1/experiments/signals",
            json={
                "run_id": run["run_id"],
                "symbol": "300750.SZ",
                "direction": "positive",
                "confidence": 0.7,
                "horizon_days": 60,
                "claims": [{"claim": "演示观点", "evidence_ids": ["legacy_ev_1"]}],
            },
        ).json()["data"]
        outcome = client.post(
            "/v1/experiments/outcomes",
            json={
                "signal_id": signal["signal_id"],
                "horizon_days": 60,
                "evaluation_date": "2026-10-12",
                "stock_return": 0.08,
                "benchmark_return": 0.02,
                "industry_return": 0.03,
                "excess_return": 0.05,
                "max_drawdown": -0.04,
            },
        )
        assert outcome.status_code == 200
        evaluation = client.get("/v1/experiments/evaluation").json()["data"]
        assert evaluation[0]["sample_count"] >= 1
