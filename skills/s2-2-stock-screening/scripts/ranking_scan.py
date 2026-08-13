#!/usr/bin/env python3
"""全市场排行扫描（2.2 skill 内部脚本，原 ranking-scan 下沉版）。

封装 westock-tool `ranking <metric> [--asc] --limit N`，字段标准化为 quote 侧 snake_case。

字段映射（易错点，源为中文列名+大写）：
- 代码 → code，名称 → name
- DIV_TTM → dividend_ratio_ttm（股息率 TTM %）
- PB_LF → pb_ratio（市净率 LF 倍）
- PE_TTM → pe_ratio（市盈率 TTM 倍）
- PS_TTM → ps_ratio（市销率 TTM 倍）
- PCF_TTM → pcf_ratio（市现率 TTM 倍）

已知限制（实测）：--universe 板块过滤未生效（返回全市场）→ 板块限定由
intersect_with_sector 脚本本地交集实现。

调用方式（Agent 在 2.2 内用 Bash 执行，不注册为 tool）：
    python scripts/ranking_scan.py --json '{"metric": "fin_valuation", "asc": true, "limit": 20}'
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

TOOL_ID = "ranking-scan"
VERSION = "1.0.0"


class RankingScanQuery(BaseModel):
    metric: str = Field("fin_valuation", min_length=1, description="排行指标名，如 fin_valuation（估值排行）")
    asc: bool = Field(False, description="True=升序（低估在前）；默认降序")
    limit: int = Field(20, ge=1, le=100, description="返回候选数上限")


class ValuationRow(BaseModel):
    code: str = Field(..., description="证券代码，如 sh601398")
    name: str = Field("", description="证券名称")
    pe_ratio: float | None = Field(None, description="市盈率 TTM（倍），源字段 PE_TTM")
    pb_ratio: float | None = Field(None, description="市净率 LF（倍），源字段 PB_LF，<1 即破净")
    dividend_ratio_ttm: float | None = Field(None, description="股息率 TTM（%），源字段 DIV_TTM")
    ps_ratio: float | None = Field(None, description="市销率 TTM（倍），源字段 PS_TTM")
    pcf_ratio: float | None = Field(None, description="市现率 TTM（倍），源字段 PCF_TTM")


class RankingScanResult(BaseModel):
    metric: str = Field(..., description="本次执行的排行指标")
    asc: bool = Field(..., description="排序方向（True=低估在前）")
    candidates: list[ValuationRow] = Field(..., description="排行候选（全市场，未按板块过滤）")
    count: int = Field(..., description="候选数量")


def run(params: dict) -> dict:
    """按排行指标扫描全市场候选，返回标准结果包 dict。"""
    try:
        query = RankingScanQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    warnings = []
    try:
        rows = wc.ranking(query.metric, asc=query.asc, limit=query.limit)
    except wc.WestockError as e:
        return ResultPackage.err(f"ranking {query.metric} 调用失败: {e}").model_dump()

    candidates = []
    for r in rows:
        code = r.get("code") or r.get("代码")
        if not code:
            continue
        candidates.append(ValuationRow(
            code=code,
            name=r.get("name") or r.get("名称", ""),
            pe_ratio=r.get("PE_TTM"),
            pb_ratio=r.get("PB_LF"),
            dividend_ratio_ttm=r.get("DIV_TTM"),
            ps_ratio=r.get("PS_TTM"),
            pcf_ratio=r.get("PCF_TTM"),
        ))
    if not candidates:
        warnings.append(f"排行 {query.metric} 无返回（可能指标名无效）")

    evidence = [
        Evidence(
            source_id="WESTOCK_TOOL", source_type="external_api",
            locator=f"ranking {query.metric} {'--asc ' if query.asc else ''}--limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.2 skill 脚本）",
        )
    ]
    result = RankingScanResult(metric=query.metric, asc=query.asc, candidates=candidates, count=len(candidates))
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
