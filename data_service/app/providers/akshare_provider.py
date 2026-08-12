from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import akshare as ak
import pandas as pd

from app.providers.base import BaseProvider, ProviderInfo


def _stock_parts(symbol: str) -> tuple[str, str]:
    normalized = symbol.strip().upper()
    code, _, exchange = normalized.partition(".")
    if len(code) != 6 or not code.isdigit() or exchange not in {"SH", "SZ"}:
        raise ValueError("首版真实采集仅支持形如 300750.SZ 或 600519.SH 的沪深股票代码")
    return code, ("sh" if exchange == "SH" else "sz") + code


def _number(value):
    if value is None or pd.isna(value):
        return None
    return float(value)


def _date_text(value) -> str:
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value)[:10]


@dataclass(frozen=True)
class AkshareProvider(BaseProvider):
    """Free sample collector backed by Sina and CNINFO through AKShare."""

    info = ProviderInfo(
        provider_id="akshare",
        name="AKShare public-data adapter",
        datasets=("companies", "prices", "financials", "announcements"),
        original_sources=("cninfo", "sina"),
        notes="AKShare is an adapter; each row records its original upstream source.",
    )

    def fetch_company(self, symbol: str) -> dict:
        code, _ = _stock_parts(symbol)
        frame = ak.stock_profile_cninfo(symbol=code)
        if frame.empty:
            raise ValueError(f"巨潮资讯未返回公司资料：{symbol}")
        row = frame.iloc[0]
        exchange = "上海证券交易所" if symbol.upper().endswith(".SH") else "深圳证券交易所"
        return {
            "symbol": symbol.upper(),
            "name": str(row.get("A股简称") or row.get("公司名称") or symbol),
            "exchange": exchange,
            "industry": None if pd.isna(row.get("所属行业")) else str(row.get("所属行业")),
            "currency": "CNY",
                "source": "cninfo_via_akshare",
                "original_source": "cninfo",
            "source_url": f"https://www.cninfo.com.cn/new/disclosure/stock?stockCode={code}",
            "is_demo": 0,
        }

    def fetch_prices(self, symbol: str, start_date: str, end_date: str) -> list[dict]:
        _, sina_symbol = _stock_parts(symbol)
        frame = ak.stock_zh_a_daily(
            symbol=sina_symbol,
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
            adjust="qfq",
        )
        source_url = f"https://finance.sina.com.cn/realstock/company/{sina_symbol}/nc.shtml"
        return [
            {
                "symbol": symbol.upper(),
                "date": _date_text(row["date"]),
                "open": _number(row["open"]),
                "high": _number(row["high"]),
                "low": _number(row["low"]),
                "close": _number(row["close"]),
                "volume": _number(row.get("volume")),
                "source": "sina_via_akshare",
                "original_source": "sina",
                "source_url": source_url,
                "is_demo": 0,
            }
            for _, row in frame.iterrows()
        ]

    def fetch_financials(self, symbol: str, years: list[int]) -> list[dict]:
        code, _ = _stock_parts(symbol)
        frame = ak.stock_financial_abstract(symbol=code)
        source_url = (
            "https://vip.stock.finance.sina.com.cn/corp/go.php/"
            f"vFD_FinanceSummary/stockid/{code}.phtml"
        )
        metric_map = {
            "revenue": ("营业总收入", "营业总收入", "CNY", 1.0),
            "net_profit_parent": ("归母净利润", "归母净利润", "CNY", 1.0),
            "operating_cash_flow": ("经营现金流量净额", "经营现金流量净额", "CNY", 1.0),
            "total_assets": ("总资产", "总资产", "CNY", 1.0),
            "gross_margin": ("毛利率", "毛利率", "ratio", 0.01),
            "roe": ("净资产收益率(ROE)", "净资产收益率", "ratio", 0.01),
        }
        by_name = {str(row["指标"]): row for _, row in frame.iterrows()}
        result = []
        for year in years:
            column = f"{year}1231"
            if column not in frame.columns:
                continue
            for metric, (source_name, metric_name, unit, scale) in metric_map.items():
                source_row = by_name.get(source_name)
                if source_row is None:
                    continue
                value = _number(source_row.get(column))
                if value is None:
                    continue
                result.append(
                    {
                        "symbol": symbol.upper(),
                        "period": f"{year}-12-31",
                        "metric": metric,
                        "metric_name": metric_name,
                        "value": value * scale,
                        "unit": unit,
                        "source": "sina_via_akshare",
                        "original_source": "sina",
                        "source_url": source_url,
                        "published_at": None,
                        "is_demo": 0,
                    }
                )
        return result

    def fetch_annual_report_announcements(
        self, symbol: str, start_date: str, end_date: str
    ) -> list[dict]:
        code, _ = _stock_parts(symbol)
        frame = ak.stock_zh_a_disclosure_report_cninfo(
            symbol=code,
            market="沪深京",
            category="年报",
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
        )
        result = []
        for _, row in frame.iterrows():
            title = str(row["公告标题"])
            if "摘要" in title or "英文" in title:
                continue
            result.append(
                {
                    "symbol": symbol.upper(),
                    "title": title,
                    "announcement_type": "annual_report",
                    "published_at": _date_text(row["公告时间"]),
                    "source": "cninfo_via_akshare",
                    "original_source": "cninfo",
                    "source_url": str(row["公告链接"]),
                    "is_demo": 0,
                }
            )
        return result
