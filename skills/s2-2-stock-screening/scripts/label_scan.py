#!/usr/bin/env python3
"""标签筛选扫描（2.2 skill 内部脚本，原 label-scan 下沉版）。

封装 westock-tool `label <labels> --limit N`，返回候选代码/名称列表。
用途：央企（shareholder_central_state）、破净（valuation_lowpb）、
汇金（shareholder_huijin）、财政部（shareholder_mof）等标签；
与 strategy 一样只返回 code/name，估值字段需 quote-batch 补全。

调用方式（Agent 在 2.2 内用 Bash 执行，不注册为 tool）：
    python scripts/label_scan.py --json '{"labels": "shareholder_huijin,shareholder_mof", "limit": 400}'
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

TOOL_ID = "label-scan"
VERSION = "1.0.0"


class LabelScanQuery(BaseModel):
    labels: str = Field(..., min_length=1, description="标签名（逗号分隔），如 shareholder_central_state,valuation_lowpb")
    limit: int = Field(20, ge=1, le=1000, description="返回候选数上限（标签池可达数百只，如汇金持股313只）")


class CandidateRow(BaseModel):
    code: str = Field(..., description="证券代码，如 sh601398")
    name: str = Field("", description="证券名称")


class LabelScanResult(BaseModel):
    labels: str = Field(..., description="本次执行的标签串")
    candidates: list[CandidateRow] = Field(..., description="标签命中的候选代码/名称列表")
    count: int = Field(..., description="候选数量")


def run(params: dict) -> dict:
    """按标签扫描全市场候选，返回标准结果包 dict。"""
    try:
        query = LabelScanQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    warnings = []
    try:
        rows = wc.label(query.labels, query.limit)
    except wc.WestockError as e:
        return ResultPackage.err(f"label {query.labels} 调用失败: {e}").model_dump()

    candidates = [
        CandidateRow(code=r.get("code", ""), name=r.get("name", ""))
        for r in rows if r.get("code")
    ]
    if not candidates:
        warnings.append(f"标签 {query.labels} 无命中（可能标签名无效）")

    evidence = [
        Evidence(
            source_id="WESTOCK_TOOL", source_type="external_api",
            locator=f"label {query.labels} --limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.2 skill 脚本）",
        )
    ]
    result = LabelScanResult(labels=query.labels, candidates=candidates, count=len(candidates))
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
