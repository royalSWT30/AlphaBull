"""
westock 数据源客户端（内部共享库，非 Tool）。

职责：以「固定命令模板 + 白名单参数」调用 westock node CLI，并把输出解析为结构化数据。
- 不暴露任意参数执行能力：所有命令在此文件内显式列出，业务工具只能调用本文件的函数。
- 输出统一为 list[dict] / dict；CLI 中的 '---' 缺失值解析为 None。
- 失败抛出 WestockError，由调用方包装成标准错误结果包。

对应数据源：
- westock-data: 行情/板块/宏观/财务/分红/K线（腾讯自选股接口）
- westock-tool: 选股/排行/标签/策略
"""

import re
import subprocess
from typing import Any, Optional

NODE = "/Users/a77/.workbuddy/binaries/node/versions/22.22.2/bin/node"
WESTOCK_DATA = (
    "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/"
    "resources/builtin-skills/westock-data/scripts/index.js"
)
WESTOCK_TOOL = (
    "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/"
    "resources/builtin-skills/westock-tool/scripts/index.js"
)
DEFAULT_TIMEOUT_MS = 20000


class WestockError(Exception):
    """westock CLI 调用失败：退出码非 0 / 超时 / 输出无法解析。"""


def _run(cli: str, args: list[str], timeout_ms: int = DEFAULT_TIMEOUT_MS) -> str:
    cmd = [NODE, cli] + [str(a) for a in args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_ms / 1000)
    except subprocess.TimeoutExpired:
        raise WestockError(f"westock 调用超时（>{timeout_ms}ms）: {' '.join(args)}")
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()[:300]
        raise WestockError(f"westock 退出码 {proc.returncode}: {detail}")
    return proc.stdout


def _to_value(raw: str) -> Any:
    """'---' → None；数字 → float；其余保留字符串。"""
    s = raw.strip()
    if s in ("", "---", "--", "-", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return s


def parse_markdown_table(text: str) -> list[dict]:
    """从 CLI 输出提取 markdown 表格 → list[dict]。

    自动跳过标题行（**xx**）、空行与 '---' 分隔线；每行 '---' 单元格 → None。
    """
    rows: list[dict] = []
    headers: Optional[list[str]] = None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
            continue
        if headers is None:
            headers = cells
            continue
        row = {}
        for h, c in zip(headers, cells):
            row[h] = _to_value(c)
        rows.append(row)
    return rows


def parse_markdown_sections(text: str) -> list[dict]:
    """解析多段批量输出（如 `#### sh600036 招商银行` 标题 + 各段表格）。

    返回 [{"title": "sh600036 招商银行", "code": "sh600036", "name": "招商银行",
            "rows": [<table rows>]}, ...]。
    批量模式还带一行 `[Batch] 状态: ...`，会被跳过。
    """
    sections: list[dict] = []
    current: Optional[dict] = None
    buffer: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("####"):
            if current is not None:
                current["rows"] = parse_markdown_table("\n".join(buffer))
                sections.append(current)
            title = line.lstrip("#").strip()
            parts = title.split(" ", 1)
            current = {
                "title": title,
                "code": parts[0],
                "name": parts[1] if len(parts) > 1 else "",
                "rows": [],
            }
            buffer = []
        else:
            buffer.append(line)
    if current is not None:
        current["rows"] = parse_markdown_table("\n".join(buffer))
        sections.append(current)
    return sections


# ─────────────────────────── westock-data ───────────────────────────

def search(keyword: str, type_: str, limit: int = 8) -> list[dict]:
    """统一搜索入口：type_ ∈ {sector, index, stock, fund, ...}。"""
    out = _run(WESTOCK_DATA, ["search", keyword, "--type", type_, "--limit", limit])
    return parse_markdown_table(out)


def quote(codes: str) -> list[dict]:
    """批量行情（个股/指数/板块/ETF/期货/外汇/可转债），codes 为逗号分隔字符串。

    返回字段含：pe_ratio / pb_ratio / dividend_ratio_ttm / total_market_cap /
    circulating_market_cap / amount(成交额) / change_percent / chg_ytd 等。
    注意：quote 侧字段名为 snake_case（与 filter/ranking 侧 PE_TTM/DIV_TTM 不同）。
    """
    out = _run(WESTOCK_DATA, ["quote", codes])
    return parse_markdown_table(out)


def sector_constituents(code: str, limit: int = 100) -> list[dict]:
    """板块成分股清单，返回去重后的 StockCode/StockName 列表。"""
    out = _run(WESTOCK_DATA, ["sector", "constituent", code, "--limit", limit])
    rows = parse_markdown_table(out)
    seen, uniq = set(), []
    for r in rows:
        key = r.get("StockCode")
        if key and key not in seen:
            seen.add(key)
            uniq.append(r)
    return uniq


def sector_search(keyword: str, scope: str, limit: int = 8) -> list[dict]:
    """按申万清单收口搜索板块：scope ∈ {industry_list_sw1, industry_list_sw2, ...}。

    与统一 search 的区别：sector search --scope 只在指定行业清单内匹配，
    不会 fan-out 到概念板块——行业池定位必须先走本函数（SW1 → SW2 → 概念兜底）。
    注意：本命令输出中文列名（代码/名称/分类），此处统一映射为 code/name/category。
    """
    out = _run(WESTOCK_DATA, ["sector", "search", keyword, "--scope", scope, "--limit", limit])
    return [
        {"code": r.get("代码") or r.get("code", ""),
         "name": r.get("名称") or r.get("name", ""),
         "category": r.get("分类") or r.get("category", "")}
        for r in parse_markdown_table(out)
    ]


def sector_quote(code: str) -> Optional[dict]:
    """板块行情（sector info 的降级路径）：quote 支持 pt 板块代码。

    sector info 子命令当前在数据源端不可用（"无法提取数据列"），
    板块规模/估值统一改用本函数：total_market_cap / pe_ratio / pb_ratio。
    注意板块 quote 的 dividend_ratio_ttm 通常为 0，板块股息率须由成分股计算。
    """
    rows = quote(code)
    return rows[0] if rows else None


def kline(code: str, period: str = "year", limit: int = 3) -> list[dict]:
    """历史 K 线（period ∈ {day, week, month, year}），用于成长性近似。"""
    out = _run(WESTOCK_DATA, ["kline", code, "--period", period, "--limit", limit])
    return parse_markdown_table(out)


def macro_indicator(name: str) -> list[dict]:
    """宏观指标最新序列，返回最新在前（或数据源默认顺序）的多行数据。

    fundcost → 利率宽表（列名 CURP_*，取最新行，SHIBOR_1Y 即 1Y 资金成本参考）
    premium_value → DividendPremium(红利溢价) / DprPct10Y(10年分位) / EquityPremium
    """
    out = _run(WESTOCK_DATA, ["macro", "indicator", name])
    return parse_markdown_table(out)


def macro_list() -> list[str]:
    """宏观指标清单（指标名列表）。"""
    out = _run(WESTOCK_DATA, ["macro", "list"])
    names = []
    for line in out.splitlines():
        line = line.strip()
        m = re.match(r"^([a-z_0-9]+)\s{2,}\S", line)
        if m:
            names.append(m.group(1))
    return names


# ─────────────────────────── westock-tool ───────────────────────────

def strategy(name: str, limit: int = 25) -> list[dict]:
    """预置策略选股（全市场），返回 code/name 列表。

    已知限制：自定义 filter 表达式对 A 股返回空 → 一律使用预置策略。
    """
    out = _run(WESTOCK_TOOL, ["strategy", name, "--limit", limit])
    return parse_markdown_table(out)


def ranking(metric: str, asc: bool = False, limit: int = 20) -> list[dict]:
    """全市场排行（metric 如 fin_valuation）。

    已知限制：--universe 板块过滤未生效（返回全市场）→ 板块限定须由业务层做交集。
    字段名：DIV_TTM / PB_LF / PE_TTM / PS_TTM（与 quote 侧 snake_case 不同）。
    """
    args = ["ranking", metric, "--limit", limit]
    if asc:
        args.append("--asc")
    out = _run(WESTOCK_TOOL, args)
    return parse_markdown_table(out)


def label(labels: str, limit: int = 20) -> list[dict]:
    """标签筛选（如 shareholder_central_state,valuation_lowpb）。"""
    out = _run(WESTOCK_TOOL, ["label", labels, "--limit", limit])
    return parse_markdown_table(out)


# ─────────────────────────── 2.2 新增封装 ───────────────────────────

def dividend_list(codes: str, years: int = 5) -> list[dict]:
    """历史分红记录（A股/港股/美股），codes 为逗号分隔字符串。

    批量模式返回多段结构（#### 代码 名称 + 各段表格），统一为：
    [{"code", "name", "records": [<分红行>]}]。
    分红行字段：reportEndDate / dividendFlag / dividendType / procedure /
    exDiviDate / cashDiviRMB(每10股派现金，元) / totalCashDiviComRMB(总分红，元) /
    dividendPlan(方案文字) 等。
    """
    out = _run(WESTOCK_DATA, ["dividend", "list", codes, "--years", years])
    sections = parse_markdown_sections(out)
    result = []
    for sec in sections:
        result.append({
            "code": sec["code"],
            "name": sec["name"],
            "records": sec["rows"],
        })
    return result


def finance(codes: str, type_: str = "lrb", num: int = 1) -> list[dict]:
    """财务报表批量查询（批量模式必须指定报表类型）。

    type_ ∈ {lrb 利润表, zcfz 资产负债表, xjll 现金流量表}。
    批量模式返回 BatchResult 表格（带 symbol 列），统一为 list[dict]。
    lrb 关键字段：BasicEPS(每股收益) / NPParentCompanyOwnersTTM(归母净利TTM) /
                  OperatingRevenueTTM(营收TTM)
    zcfz 关键字段：TotalLiability(总负债) / TotalShareholderEquity(股东权益合计) /
                  SEWithoutMI(归母权益)
    xjll 关键字段：NetOperateCashFlow(经营现金流) / NetOperateCashFlowTTM /
                  FCFE / FCFF
    金额单位均为「元」。
    """
    out = _run(WESTOCK_DATA, ["finance", codes, "--type", type_, "--num", num])
    return parse_markdown_table(out)
