from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.config import WESTOCK_CLI_PATH, WESTOCK_PACKAGE_VERSION, WESTOCK_TIMEOUT_SECONDS
from app.providers.base import BaseProvider, ProviderInfo


class WeStockNotConfigured(RuntimeError):
    pass


def _westock_symbol(symbol: str) -> str:
    code, separator, exchange = symbol.strip().upper().partition(".")
    if not separator:
        raise ValueError("证券代码必须包含市场后缀，例如 300750.SZ")
    prefixes = {"SH": "sh", "SZ": "sz", "BJ": "bj", "HK": "hk", "US": "us"}
    if exchange not in prefixes:
        raise ValueError(f"WeStock 暂不支持市场后缀：{exchange}")
    return f"{prefixes[exchange]}{code}"


def _number(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.strip().replace(",", "").replace("%", "")
    if not cleaned or cleaned in {"-", "--", "N/A", "null"}:
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", cleaned)
    return float(match.group()) if match else None


def parse_markdown_tables(text: str) -> list[list[dict[str, str]]]:
    """Parse the stable subset of Markdown tables emitted by the CLI."""
    lines = text.splitlines()
    tables: list[list[dict[str, str]]] = []
    index = 0
    while index + 1 < len(lines):
        header = lines[index].strip()
        separator = lines[index + 1].strip()
        if "|" not in header or not re.match(r"^\|?\s*:?-{3,}", separator):
            index += 1
            continue
        columns = [cell.strip() for cell in header.strip("|").split("|")]
        index += 2
        rows: list[dict[str, str]] = []
        while index < len(lines) and "|" in lines[index]:
            values = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
            if len(values) == len(columns):
                rows.append(dict(zip(columns, values)))
            index += 1
        if rows:
            tables.append(rows)
    return tables


def _pick(row: dict[str, str], *aliases: str) -> str | None:
    normalized = {re.sub(r"[\s_()（）]", "", key).lower(): value for key, value in row.items()}
    for alias in aliases:
        key = re.sub(r"[\s_()（）]", "", alias).lower()
        if key in normalized:
            return normalized[key]
    return None


@dataclass(frozen=True)
class WeStockProvider(BaseProvider):
    """Adapter around a reviewed local installation of westock-data-clawhub.

    It intentionally does not install packages or invoke `npx -y`.  Operations
    must point WESTOCK_CLI_PATH at an administrator-reviewed launcher.
    """

    cli_path: str = WESTOCK_CLI_PATH
    timeout_seconds: int = WESTOCK_TIMEOUT_SECONDS

    info = ProviderInfo(
        provider_id="westock",
        name="WeStock data skill adapter",
        datasets=("prices", "financial_statements", "capital_flow", "market_calendar"),
        original_sources=("tencent_self_selected_stock",),
        notes="Optional validation source; requires a reviewed local CLI installation.",
    )

    @property
    def enabled(self) -> bool:
        return bool(self.cli_path and Path(self.cli_path).is_file())

    def describe(self) -> dict:
        data = super().describe()
        data.update(
            {
                "status": "available" if self.enabled else "configuration_required",
                "package_version": WESTOCK_PACKAGE_VERSION,
                "execution_policy": "reviewed_local_binary_only",
                "configuration": "Set WESTOCK_CLI_PATH" if not self.enabled else None,
            }
        )
        return data

    def _run(self, operation: str, *arguments: str) -> str:
        if not self.enabled:
            raise WeStockNotConfigured(
                "WeStock 未启用：请先审核并安装固定版本，再设置 WESTOCK_CLI_PATH"
            )
        allowed = {"kline", "finance", "flow", "calendar"}
        if operation not in allowed:
            raise ValueError(f"不允许的 WeStock 操作：{operation}")
        command = [self.cli_path, operation, *arguments]
        if Path(self.cli_path).suffix.lower() in {".cmd", ".bat"}:
            # npm global launchers on Windows are batch files.  Arguments are
            # still constructed by this adapter and the operation is allowlisted.
            command = [
                os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c",
                subprocess.list2cmdline(command),
            ]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.timeout_seconds,
            check=False,
            shell=False,
        )
        if completed.returncode != 0:
            message = (completed.stderr or completed.stdout).strip()[:1000]
            raise RuntimeError(f"WeStock 调用失败（{completed.returncode}）：{message}")
        if len(completed.stdout) > 5_000_000:
            raise RuntimeError("WeStock 输出超过 5MB 安全上限")
        return completed.stdout

    def fetch_prices(self, symbol: str, start_date: str, end_date: str) -> list[dict]:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        limit = min(2000, max(30, (end - start).days * 2))
        output = self._run(
            "kline", _westock_symbol(symbol), "--period", "day", "--limit", str(limit),
            "--fq", "qfq",
        )
        tables = parse_markdown_tables(output)
        if not tables:
            raise RuntimeError("WeStock kline 输出中未找到可解析的 Markdown 表格")
        rows: list[dict] = []
        for table in tables:
            for raw in table:
                date_text = _pick(raw, "日期", "时间", "date", "time")
                if not date_text:
                    continue
                date_text = date_text[:10]
                if date_text < start_date or date_text > end_date:
                    continue
                open_price = _number(_pick(raw, "开盘", "open"))
                high = _number(_pick(raw, "最高", "high"))
                low = _number(_pick(raw, "最低", "low"))
                close = _number(_pick(raw, "收盘", "close", "现价"))
                if None in (open_price, high, low, close):
                    continue
                rows.append(
                    {
                        "symbol": symbol.upper(),
                        "date": date_text,
                        "open": open_price,
                        "high": high,
                        "low": low,
                        "close": close,
                        "volume": _number(_pick(raw, "成交量", "volume", "vol")),
                        "source": "tencent_via_westock",
                        "original_source": "tencent_self_selected_stock",
                        "source_url": "https://stockapp.finance.qq.com/",
                        "is_demo": 0,
                    }
                )
        if not rows:
            raise RuntimeError("WeStock kline 表格字段与当前适配器不兼容，请保留原始输出排查")
        return sorted(rows, key=lambda item: item["date"])

    def fetch_financial_tables(self, symbol: str) -> dict:
        output = self._run("finance", _westock_symbol(symbol))
        return {
            "symbol": symbol.upper(),
            "source": "tencent_via_westock",
            "tables": parse_markdown_tables(output),
            "raw_text": output,
        }
