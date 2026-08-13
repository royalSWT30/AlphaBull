#!/usr/bin/env python3
"""历史年线脚本（2.1 skill 内部脚本，原 kline-annual 工具下沉版）。

返回近 N 年年线收盘价，并计算相邻年份涨跌（yoy_pct），作为行业成长性近似。
**数据陷阱固化**：westock 年线返回是倒序（最新在前），必须先正序再算相邻 yoy，
否则会把 2025→2024 的涨跌当成 2024→2025（方向算反）。
仅 2.1（Step 2 成长性近似）调用，故放本 skill 的 scripts/，不注册为 tool。

调用方式（Agent 在 2.1 内用 Bash 执行）：
    python scripts/kline_annual.py --json '{"code": "sz399986", "years": 3}'
或 stdin 传入 JSON。输出标准结果包 JSON（status/data/evidence/warnings/error）。

证据策略：westock 年线证据透传，query_or_method 标注「2.1 skill 脚本」；
年线仅作成长性近似，非官方增速数据。
"""

import json
import os
import sys
from datetime import datetime

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402
from common import westock_client as wc  # noqa: E402

TOOL_ID = "kline-annual"
VERSION = "1.0.0"


class KlineAnnualQuery(BaseModel):
    code: str = Field(..., description="证券/指数代码，如 sz399986")
    years: int = Field(3, ge=2, le=10, description="年线年数")


class AnnualBar(BaseModel):
    year: str = Field(..., description="年份，如 2024")
    close: float | None = Field(None, description="该年收盘价（指数点位）")
    yoy_pct: float | None = Field(None, description="相对上一年收盘涨跌幅（%），首年无")


class KlineAnnualResult(BaseModel):
    code: str = Field(..., description="证券/指数代码")
    bars: list[AnnualBar] = Field(..., description="年线明细（时间正序，最新在后）")
    growth_approx: str = Field(..., description='近似年化涨跌文案，如 "近 2 年年线平均涨跌 +0.4%（年线近似）" 或 "数据不足"')
    note: str = Field("年线仅作成长性近似，非官方增速数据", description="说明")


def run(params: dict) -> dict:
    try:
        query = KlineAnnualQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    try:
        rows = wc.kline(query.code, "year", query.years)
    except wc.WestockError as e:
        return ResultPackage.err(f"数据源调用失败: {e}").model_dump()

    warnings = []
    if not rows:
        warnings.append("年线无返回，成长性数据不足")
        result = KlineAnnualResult(code=query.code, bars=[], growth_approx="数据不足")
        return ResultPackage.ok(result.model_dump(), [], warnings).model_dump()

    # 数据源最新在前 → 倒序成时间正序，再计算相邻年份涨跌（首年无 yoy）
    rows = rows[::-1]
    bars = []
    prev_close = None
    for r in rows:
        close = r.get("last")
        yoy = None
        if close is not None and prev_close is not None and prev_close:
            yoy = round((float(close) - float(prev_close)) / float(prev_close) * 100, 2)
        bars.append(AnnualBar(year=str(r.get("date", ""))[:4], close=close, yoy_pct=yoy))
        if close is not None:
            prev_close = float(close)

    yoy_values = [b.yoy_pct for b in bars if b.yoy_pct is not None]
    if yoy_values:
        avg = sum(yoy_values) / len(yoy_values)
        growth_approx = f"近 {len(yoy_values)} 年年线平均涨跌 {avg:+.1f}%（年线近似）"
    else:
        growth_approx = "数据不足"

    # 当年（进行中）年线未走完：参与样本但显式标注
    if bars and bars[-1].year == str(datetime.now().year) and bars[-1].yoy_pct is not None:
        warnings.append("最新年份为当年（年线未走完），平均已含当年数据，仅作近似参考")

    evidence = [Evidence(
        source_id="WESTOCK_DATA", source_type="external_api",
        locator=f"kline {query.code} --period year --limit {query.years}",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
    )]
    result = KlineAnnualResult(code=query.code, bars=bars, growth_approx=growth_approx)
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
