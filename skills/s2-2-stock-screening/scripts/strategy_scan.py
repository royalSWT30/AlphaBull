#!/usr/bin/env python3
"""预置策略选股扫描（2.2 skill 内部脚本，原 strategy-scan 下沉版）。

封装 westock-tool `strategy <name> --limit N`，返回候选代码/名称列表。
通用化设计：不限定 high_dividend，支持任意预置策略名
（high_dividend 高股息 / pb_roe PB-ROE 质量价值等）。

已知限制（实测）：
- 自定义 filter 表达式对 A 股返回空 → 一律使用预置策略；
- --universe 板块过滤未生效 → 板块限定由 intersect_with_sector 脚本本地交集实现。
strategy 侧只返回 code/name，估值字段需后续 quote-batch 补全。

调用方式（Agent 在 2.2 内用 Bash 执行，不注册为 tool）：
    python scripts/strategy_scan.py --json '{"strategy": "high_dividend", "limit": 25}'
或 stdin 传入 JSON。输出标准结果包 JSON。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402
from common import westock_client as wc  # noqa: E402

TOOL_ID = "strategy-scan"
VERSION = "1.0.0"


class StrategyScanQuery(BaseModel):
    strategy: str = Field(..., min_length=1, description="预置策略名，如 high_dividend（高股息）/ pb_roe（PB-ROE）")
    limit: int = Field(25, ge=1, le=100, description="返回候选数上限")


class CandidateRow(BaseModel):
    code: str = Field(..., description="证券代码，如 sh601398")
    name: str = Field("", description="证券名称")


class StrategyScanResult(BaseModel):
    strategy: str = Field(..., description="本次执行的策略名")
    candidates: list[CandidateRow] = Field(..., description="策略命中的候选代码/名称列表（全市场，未按板块过滤）")
    count: int = Field(..., description="候选数量")


def run(params: dict) -> dict:
    """按预置策略扫描全市场候选，返回标准结果包 dict。"""
    try:
        query = StrategyScanQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    warnings = []
    try:
        rows = wc.strategy(query.strategy, query.limit)
    except wc.WestockError as e:
        return ResultPackage.err(f"strategy {query.strategy} 调用失败: {e}").model_dump()

    candidates = [
        CandidateRow(code=r.get("code", ""), name=r.get("name", ""))
        for r in rows if r.get("code")
    ]
    if not candidates:
        warnings.append(f"策略 {query.strategy} 无命中（可能策略名无效或市场无标的）")

    evidence = [
        Evidence(
            source_id="WESTOCK_TOOL", source_type="external_api",
            locator=f"strategy {query.strategy} --limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.2 skill 脚本）",
        )
    ]
    result = StrategyScanResult(strategy=query.strategy, candidates=candidates, count=len(candidates))
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
