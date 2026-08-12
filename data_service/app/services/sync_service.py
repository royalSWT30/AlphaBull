from datetime import date, timedelta

from app.providers.akshare_provider import AkshareProvider
from app.providers.base import BaseProvider
from app.repository import Repository


ALLOWED_DATASETS = {"prices", "financials", "announcements"}


class SyncService:
    def __init__(self, repository: Repository, provider: BaseProvider | None = None):
        self.repository = repository
        self.provider = provider or AkshareProvider()

    def run(
        self,
        *,
        symbols: list[str],
        datasets: list[str],
        start_date: date | None,
        end_date: date | None,
        financial_years: list[int] | None,
    ) -> dict:
        normalized_datasets = list(dict.fromkeys(datasets))
        unsupported = set(normalized_datasets) - ALLOWED_DATASETS
        if unsupported:
            raise ValueError(f"不支持的数据类型：{', '.join(sorted(unsupported))}")

        today = date.today()
        resolved_end = end_date or today
        resolved_start = start_date or (resolved_end - timedelta(days=45))
        years = financial_years or [today.year - 3, today.year - 2, today.year - 1]

        details: dict[str, dict] = {}
        errors: list[str] = []
        affected_rows = 0

        for raw_symbol in symbols:
            symbol = raw_symbol.strip().upper()
            symbol_result = {"company": 0, "prices": 0, "financials": 0, "announcements": 0}
            details[symbol] = symbol_result

            try:
                company = self.provider.fetch_company(symbol)
                self.repository.upsert_company(company)
                symbol_result["company"] = 1
            except Exception as exc:
                if not self.repository.get_company(symbol):
                    errors.append(f"{symbol} 公司资料：{exc}")
                    continue
                errors.append(f"{symbol} 公司资料沿用缓存：{exc}")

            if "prices" in normalized_datasets:
                try:
                    price_start = self._missing_price_start(
                        symbol, resolved_start, resolved_end
                    )
                    if price_start is None:
                        symbol_result["prices"] = len(
                            self.repository.get_prices(
                                symbol,
                                resolved_start.isoformat(),
                                resolved_end.isoformat(),
                                limit=500,
                            )
                        )
                    else:
                        rows = self.provider.fetch_prices(
                            symbol, price_start.isoformat(), resolved_end.isoformat()
                        )
                        count = self.repository.replace_demo_prices(symbol, rows)
                        self.repository.add_source_observations(
                            self._price_observations(rows, batch_id=f"sync:{symbol}:prices")
                        )
                        symbol_result["prices"] = count
                        affected_rows += count
                except Exception as exc:
                    errors.append(f"{symbol} 行情：{exc}")

            if "financials" in normalized_datasets:
                try:
                    rows = self.provider.fetch_financials(symbol, years)
                    count = self.repository.replace_demo_financials(symbol, rows)
                    self.repository.add_source_observations(
                        self._financial_observations(rows, batch_id=f"sync:{symbol}:financials")
                    )
                    symbol_result["financials"] = count
                    affected_rows += count
                except Exception as exc:
                    errors.append(f"{symbol} 财务：{exc}")

            if "announcements" in normalized_datasets:
                try:
                    rows = self.provider.fetch_annual_report_announcements(
                        symbol, resolved_start.isoformat(), resolved_end.isoformat()
                    )
                    count = self.repository.replace_demo_announcements(symbol, rows)
                    symbol_result["announcements"] = count
                    affected_rows += count
                except Exception as exc:
                    errors.append(f"{symbol} 公告：{exc}")

        requested_count = len(symbols) * len(normalized_datasets)
        successful_count = sum(
            1 for result in details.values() for dataset in normalized_datasets if result[dataset] > 0
        )
        if successful_count == requested_count and not errors:
            status = "completed"
        elif affected_rows > 0:
            status = "partial"
        else:
            status = "failed"
        return {
            "status": status,
            "affected_rows": affected_rows,
            "details": details,
            "errors": errors,
            "resolved_start_date": resolved_start.isoformat(),
            "resolved_end_date": resolved_end.isoformat(),
            "financial_years": years,
        }

    def _missing_price_start(
        self, symbol: str, requested_start: date, requested_end: date,
    ) -> date | None:
        """Return the uncovered tail start for daily prices.

        The MVP fills the common append-only gap and avoids re-downloading an
        already covered range. Exchange-calendar-aware internal holes remain a
        quality check for the next stage.
        """
        existing = self.repository.get_prices(
            symbol, requested_start.isoformat(), requested_end.isoformat(), limit=500
        )
        real = [row for row in existing if not row.get("is_demo")]
        if not real:
            return requested_start
        latest = max(date.fromisoformat(row["date"]) for row in real)
        if latest >= requested_end:
            return None
        return max(requested_start, latest + timedelta(days=1))

    @staticmethod
    def _price_observations(rows: list[dict], batch_id: str) -> list[dict]:
        result = []
        for row in rows:
            for field in ("open", "high", "low", "close", "volume"):
                result.append(
                    {
                        "dataset": "prices",
                        "entity_key": f"{row['symbol']}:{row['date']}",
                        "field_name": field,
                        "observed_value": None if row.get(field) is None else str(row[field]),
                        "unit": "shares" if field == "volume" else "CNY",
                        "source": row["source"],
                        "original_source": row.get("original_source"),
                        "source_url": row.get("source_url"),
                        "period_date": row["date"],
                        "published_at": row["date"],
                        "available_at": row["date"],
                        "batch_id": batch_id,
                        "is_demo": row.get("is_demo", 0),
                    }
                )
        return result

    @staticmethod
    def _financial_observations(rows: list[dict], batch_id: str) -> list[dict]:
        return [
            {
                "dataset": "financials",
                "entity_key": f"{row['symbol']}:{row['period']}",
                "field_name": row["metric"],
                "observed_value": None if row.get("value") is None else str(row["value"]),
                "unit": row.get("unit"),
                "source": row["source"],
                "original_source": row.get("original_source"),
                "source_url": row.get("source_url"),
                "period_date": row["period"],
                "published_at": row.get("published_at"),
                "available_at": row.get("published_at"),
                "batch_id": batch_id,
                "is_demo": row.get("is_demo", 0),
            }
            for row in rows
        ]
