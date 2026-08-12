from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


class DataServiceError(RuntimeError):
    pass


@dataclass
class DataClient:
    base_url: str = "http://127.0.0.1:8000"
    timeout: float = 30.0
    api_key: str | None = None

    def _request(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        headers = dict(kwargs.pop("headers", {}) or {})
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        try:
            with httpx.Client(base_url=self.base_url, timeout=self.timeout) as client:
                response = client.request(method, path, headers=headers, **kwargs)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            raise DataServiceError(
                f"数据服务返回 {exc.response.status_code}: {exc.response.text}"
            ) from exc
        except httpx.HTTPError as exc:
            raise DataServiceError(f"无法访问数据服务：{exc}") from exc

    def health(self) -> dict:
        return self._request("GET", "/health")

    def data_status(self, symbol: str, datasets: list[str] | None = None) -> dict:
        return self._request(
            "GET",
            "/v1/data/status",
            params={"symbol": symbol, "datasets": ",".join(datasets or ["prices", "financials", "announcements", "evidence"])},
        )

    def prepare_data(
        self, symbols: list[str], datasets: list[str] | None = None,
        start_date: str | None = None, end_date: str | None = None,
        financial_years: list[int] | None = None,
    ) -> dict:
        payload = {
            "symbols": symbols,
            "datasets": datasets or ["prices", "financials", "announcements"],
            "start_date": start_date,
            "end_date": end_date,
            "financial_years": financial_years,
        }
        return self._request("POST", "/v1/data/prepare", json=payload)

    def company_snapshot(self, symbol: str, as_of: str | None = None) -> dict:
        result = self._request(
            "GET", f"/v1/research/company/{symbol}/snapshot",
            params={"as_of": as_of} if as_of else None,
        )
        return result

    def query(
        self, symbol: str, datasets: list[str] | None = None,
        as_of: str | None = None, require_non_demo: bool = False,
        minimum_quality: float = 0.0,
    ) -> dict:
        return self._request(
            "POST", "/v1/query",
            json={
                "symbol": symbol,
                "datasets": datasets or ["company", "prices", "financials", "announcements", "evidence"],
                "as_of": as_of,
                "require_non_demo": require_non_demo,
                "minimum_quality": minimum_quality,
            },
        )

    def snapshot(self, snapshot_id: str) -> dict:
        return self._request("GET", f"/v1/snapshots/{snapshot_id}")

    def audit(self, symbol: str, external_validation: bool = False, days: int = 30) -> dict:
        return self._request(
            "POST", "/v1/audit/run",
            json={"symbol": symbol, "external_validation": external_validation, "days": days},
        )

    def require_trusted(self, snapshot: dict, minimum_quality: float = 0.8) -> dict:
        metadata = snapshot["metadata"]
        errors = []
        if metadata["is_demo"]:
            errors.append("包含演示数据")
        if metadata["coverage"] != "complete":
            errors.append(f"覆盖状态为 {metadata['coverage']}")
        if metadata["validation_status"] == "conflicted":
            errors.append("存在多源冲突")
        if metadata["quality_score"] < minimum_quality:
            errors.append(f"质量分 {metadata['quality_score']} 低于 {minimum_quality}")
        if errors:
            raise DataServiceError("研究快照不可用于正式分析：" + "；".join(errors))
        return snapshot

    def search_evidence(
        self, query: str, symbol: str | None = None,
        document_types: list[str] | None = None,
        available_before: str | None = None, top_k: int = 8,
    ) -> dict:
        return self._request(
            "POST", "/v1/evidence/search",
            json={
                "query": query,
                "symbol": symbol,
                "document_types": document_types,
                "available_before": available_before,
                "top_k": top_k,
            },
        )

    def macro_series(
        self, series_id: str, start_date: str | None = None,
        end_date: str | None = None, as_of: str | None = None,
    ) -> dict:
        params = {key: value for key, value in {
            "start_date": start_date, "end_date": end_date, "as_of": as_of,
        }.items() if value is not None}
        return self._request("GET", f"/v1/macro/series/{series_id}", params=params)

    def register_run(
        self, agent_name: str, snapshot_id: str, **metadata,
    ) -> dict:
        payload = {
            "agent_name": agent_name,
            "snapshot_id": snapshot_id,
            "agent_version": metadata.pop("agent_version", None),
            "model": metadata.pop("model", None),
            "prompt_version": metadata.pop("prompt_version", None),
            "metadata": metadata,
        }
        return self._request("POST", "/v1/feedback/runs", json=payload)["data"]

    def register_signal(
        self, run_id: str, symbol: str, direction: str, horizon_days: int,
        claims: list[dict] | None = None, **fields,
    ) -> dict:
        payload = {
            "run_id": run_id,
            "symbol": symbol,
            "direction": direction,
            "horizon_days": horizon_days,
            "claims": claims or [],
            **fields,
        }
        return self._request("POST", "/v1/feedback/signals", json=payload)["data"]
