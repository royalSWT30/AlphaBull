#!/usr/bin/env python3
"""宏观指标查询脚本（2.1 skill 内部脚本，原 macro-indicator 工具下沉版）。

返回指标最新序列：latest 行（全字段）+ columns + n_rows。
不做语义映射（fundcost 取哪列、premium_value 怎么读由 SKILL.md 判定），
只保证结构化返回与证据可追溯。仅 2.1（Step 5 宏观）调用，故放本 skill 的
scripts/，不注册为 tool。

调用方式（Agent 在 2.1 内用 Bash 执行）：
    python scripts/macro_indicator.py --json '{"indicator": "premium_value"}'
或 stdin 传入 JSON。输出标准结果包 JSON（status/data/evidence/warnings/error）。

证据策略：westock 宏观证据透传，query_or_method 标注「2.1 skill 脚本」；
列语义（CURP_SHIBOR_1Y / DividendPremium / DprPct10Y）由 SKILL.md Step 5 写死。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402
from common import westock_client as wc  # noqa: E402

TOOL_ID = "macro-indicator"
VERSION = "1.0.0"


class MacroIndicatorQuery(BaseModel):
    indicator: str = Field(..., description="宏观指标名，如 fundcost / premium_value（见 macro list）")


class MacroIndicatorResult(BaseModel):
    indicator: str = Field(..., description="宏观指标名")
    latest: dict = Field(default_factory=dict, description="最新一行全字段（字段语义见 columns，单位随指标：利率类 %、分位类 0-100）")
    columns: list[str] = Field(default_factory=list, description="字段清单")
    n_rows: int = Field(0, description="返回行数")


def run(params: dict) -> dict:
    try:
        query = MacroIndicatorQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    try:
        rows = wc.macro_indicator(query.indicator)
    except wc.WestockError as e:
        return ResultPackage.err(f"数据源调用失败: {e}").model_dump()

    warnings = []
    if not rows:
        warnings.append(f"指标 {query.indicator} 无返回，按降级协议走公开检索")
        result = MacroIndicatorResult(indicator=query.indicator)
        return ResultPackage.ok(result.model_dump(), [], warnings).model_dump()

    latest = rows[0]
    # 数值/None 序列化
    latest = {k: (None if v is None else v) for k, v in latest.items()}

    evidence = [Evidence(
        source_id="WESTOCK_DATA", source_type="external_api",
        locator=f"macro indicator {query.indicator}",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
    )]
    result = MacroIndicatorResult(
        indicator=query.indicator,
        latest=latest,
        columns=list(latest.keys()),
        n_rows=len(rows),
    )
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
