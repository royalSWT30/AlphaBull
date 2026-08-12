from __future__ import annotations

from datetime import date, datetime, timezone
from statistics import mean

from app.repository import Repository


class QualityService:
    def __init__(self, repository: Repository):
        self.repository = repository

    @staticmethod
    def metadata_for(records: list[dict], *, as_of: str | None = None) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        if not records:
            return {
                "as_of": as_of or now,
                "available_at": None,
                "sources": [],
                "is_demo": False,
                "freshness": "missing",
                "coverage": "missing",
                "validation_status": "unverified",
                "quality_score": 0.0,
                "warnings": ["没有可用数据"],
            }

        sources = sorted({item.get("source") for item in records if item.get("source")})
        all_demo = all(bool(item.get("is_demo")) for item in records)
        any_demo = any(bool(item.get("is_demo")) for item in records)
        available_values = [
            item.get("available_at") or item.get("published_at") or item.get("fetched_at")
            for item in records
        ]
        available_values = [value for value in available_values if value]
        warnings = []
        if any_demo:
            warnings.append("结果包含联调演示数据，不可用于投资决策")
        validation_status = "verified" if len(sources) >= 2 and not any_demo else "provisional"
        score = 0.9 if not any_demo else 0.35
        if len(sources) >= 2:
            score = min(1.0, score + 0.05)
        return {
            "as_of": as_of or now,
            "available_at": max(available_values) if available_values else None,
            "sources": sources,
            "is_demo": all_demo,
            "freshness": "fresh",
            "coverage": "complete",
            "validation_status": validation_status,
            "quality_score": round(score, 2),
            "warnings": warnings,
        }

    def validate_numeric_observations(
        self, dataset: str, entity_key: str, field_name: str, tolerance: float = 0.01,
    ) -> dict:
        rows = self.repository.get_source_observations(dataset, entity_key, field_name)
        numeric = []
        for row in rows:
            try:
                numeric.append((row, float(row["observed_value"])))
            except (TypeError, ValueError):
                continue
        if not numeric:
            return {
                "validation_status": "unverified",
                "confidence": 0.0,
                "source_count": 0,
                "max_deviation": None,
            }
        values = [value for _, value in numeric]
        center = mean(values)
        deviation = 0.0 if center == 0 else max(abs(value - center) / abs(center) for value in values)
        source_count = len({row["source"] for row, _ in numeric})
        status = "verified" if source_count >= 2 and deviation <= tolerance else "provisional"
        if source_count >= 2 and deviation > tolerance:
            status = "conflicted"
            self.repository.add_quality_issue(
                dataset, entity_key, "cross_source_deviation", "high",
                {"field_name": field_name, "max_deviation": deviation, "tolerance": tolerance},
            )
        return {
            "validation_status": status,
            "confidence": round(max(0.0, min(1.0, 0.65 + 0.1 * source_count - deviation)), 4),
            "source_count": source_count,
            "max_deviation": round(deviation, 6),
        }

    def data_status(self, symbol: str, datasets: list[str]) -> dict:
        status: dict[str, dict] = {}
        for dataset in datasets:
            if dataset == "prices":
                records = self.repository.get_prices(symbol, limit=1)
            elif dataset == "financials":
                records = self.repository.get_financials(symbol)
            elif dataset == "announcements":
                records = self.repository.get_announcements(symbol, limit=1)
            elif dataset == "evidence":
                records = self.repository.search_evidence_chunks("", symbol=symbol, top_k=1)
            else:
                records = []
            status[dataset] = self.metadata_for(records)
        missing = [key for key, value in status.items() if value["coverage"] == "missing"]
        return {
            "symbol": symbol.upper(),
            "ready": not missing,
            "datasets": status,
            "missing": missing,
            "stale": [],
            "recommended_action": "prepare" if missing else "query",
        }
