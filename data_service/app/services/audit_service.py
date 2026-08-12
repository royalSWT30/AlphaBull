from __future__ import annotations

from datetime import date, timedelta

from app.providers.westock_provider import WeStockNotConfigured, WeStockProvider
from app.repository import Repository
from app.services.provider_router import ProviderRouter
from app.services.sync_service import SyncService


class AuditService:
    def __init__(self, repository: Repository, router: ProviderRouter):
        self.repository = repository
        self.router = router

    def run(self, symbol: str, *, external_validation: bool = False, days: int = 30) -> dict:
        symbol = symbol.upper()
        prices = self.repository.get_prices(symbol, limit=max(days, 30))
        issues: list[dict] = []
        for row in prices:
            values = [row.get("open"), row.get("high"), row.get("low"), row.get("close")]
            if any(value is None for value in values):
                issues.append(self._issue(symbol, row["date"], "missing_ohlc", "high", row))
            elif row["high"] < max(row["open"], row["close"], row["low"]):
                issues.append(self._issue(symbol, row["date"], "invalid_high", "high", row))
            elif row["low"] > min(row["open"], row["close"], row["high"]):
                issues.append(self._issue(symbol, row["date"], "invalid_low", "high", row))
            if row.get("volume") is not None and row["volume"] < 0:
                issues.append(self._issue(symbol, row["date"], "negative_volume", "high", row))

        validation = {"requested": external_validation, "status": "not_requested", "compared": 0}
        if external_validation:
            validation = self._validate_with_westock(symbol, prices, days)

        return {
            "symbol": symbol,
            "local_rows_checked": len(prices),
            "issue_count": len(issues),
            "issues": issues,
            "external_validation": validation,
        }

    def _issue(self, symbol: str, row_date: str, name: str, severity: str, details: dict) -> dict:
        issue_id = self.repository.add_quality_issue(
            "prices", f"{symbol}:{row_date}", name, severity, details
        )
        return {"issue_id": issue_id, "check_name": name, "severity": severity, "date": row_date}

    def _validate_with_westock(self, symbol: str, local: list[dict], days: int) -> dict:
        provider = self.router.get("westock")
        assert isinstance(provider, WeStockProvider)
        end = date.today()
        start = end - timedelta(days=max(days * 2, 60))
        try:
            remote = provider.fetch_prices(symbol, start.isoformat(), end.isoformat())
        except WeStockNotConfigured as exc:
            return {"requested": True, "status": "skipped", "reason": str(exc), "compared": 0}
        except Exception as exc:
            return {"requested": True, "status": "failed", "reason": str(exc), "compared": 0}

        observations = SyncService._price_observations(
            remote, batch_id=f"audit:{symbol}:westock"
        )
        self.repository.add_source_observations(observations)
        local_by_date = {row["date"]: row for row in local}
        conflicts = 0
        compared = 0
        for row in remote:
            cached = local_by_date.get(row["date"])
            if not cached or not cached.get("close"):
                continue
            compared += 1
            deviation = abs(row["close"] - cached["close"]) / abs(cached["close"])
            if deviation > 0.005:
                conflicts += 1
                self.repository.add_quality_issue(
                    "prices", f"{symbol}:{row['date']}", "westock_close_deviation", "high",
                    {"cached": cached["close"], "westock": row["close"], "deviation": deviation},
                )
        return {
            "requested": True,
            "status": "conflicted" if conflicts else "verified",
            "provider": "westock",
            "compared": compared,
            "conflicts": conflicts,
        }
