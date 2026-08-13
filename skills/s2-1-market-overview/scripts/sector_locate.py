#!/usr/bin/env python3
"""板块定位脚本（2.1 skill 脚本，原 sector-locate 工具下沉版）。

按行业关键词搜索候选板块（申万一级 → 申万二级 → 概念兜底）与基准指数，
返回结构化候选列表并给出推荐（优先申万一级），供 Agent 人机交互确认行业范围。
本副本供 s2-1-market-overview 使用（同款脚本同时存在于 2.1/2.2 各自 scripts/ 下），
故放本 skill 内置脚本目录（scripts/），不注册为 tool。

调用方式（Agent 在 skill 内用 Bash 执行）：
    python scripts/sector_locate.py --json '{"keyword": "银行"}'
或 stdin 传入 JSON。输出标准结果包 JSON（status/data/evidence/warnings/error）。

证据策略：westock 检索证据透传，query_or_method 标注「2.1 skill 脚本」；
禁止凭记忆猜测板块/指数代码。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402
from common import westock_client as wc  # noqa: E402

TOOL_ID = "sector-locate"
VERSION = "1.0.0"


class SectorLocateQuery(BaseModel):
    keyword: str = Field(..., description="行业关键词，如：银行 / 煤炭 / 电力")
    limit: int = Field(8, ge=1, le=20, description="每类候选最多返回条数")


class SectorCandidate(BaseModel):
    code: str = Field(..., description="板块代码，pt 开头，如 pt01801780")
    name: str = Field(..., description="板块名称")
    category: str = Field("", description="板块层级/来源，如：申万一级行业清单 / 申万二级行业清单")


class IndexCandidate(BaseModel):
    code: str = Field(..., description="指数代码，如 sz399986")
    name: str = Field(..., description="指数名称")


class SectorLocateResult(BaseModel):
    sectors: list[SectorCandidate] = Field(..., description="板块候选列表")
    indices: list[IndexCandidate] = Field(..., description="指数候选列表（可能为空，见 warning）")
    recommended: str = Field(..., description="推荐板块代码（优先申万一级行业）")
    recommended_name: str = Field("", description="推荐板块名称")


def run(params: dict) -> dict:
    try:
        query = SectorLocateQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    try:
        # 三级定位：申万一级 → 申万二级 → 通用搜索（概念清单）兜底
        sw1 = wc.sector_search(query.keyword, "industry_list_sw1", query.limit)
        sw2 = wc.sector_search(query.keyword, "industry_list_sw2", query.limit)
        generic = wc.search(query.keyword, "sector", query.limit)
        indices = wc.search(query.keyword, "index", query.limit)
    except wc.WestockError as e:
        return ResultPackage.err(f"数据源调用失败: {e}").model_dump()

    def _cand(r: dict, category: str) -> SectorCandidate:
        return SectorCandidate(code=r.get("code", ""), name=r.get("name", ""), category=category)

    # 合并候选：SW1 优先展示，其次 SW2，最后通用（概念）
    sec_cands = (
        [_cand(r, "申万一级行业清单") for r in sw1]
        + [_cand(r, "申万二级行业清单") for r in sw2]
        + [_cand(r, "概念/其它板块") for r in generic]
    )
    idx_cands = [
        IndexCandidate(code=r.get("code", ""), name=r.get("name", ""))
        for r in indices
    ]

    # 推荐：优先申万一级，无一级回退申万二级，再无回退概念首个
    recommended, recommended_name = "", ""
    if sw1:
        recommended, recommended_name = sw1[0].get("code", ""), sw1[0].get("name", "")
    elif sw2:
        recommended, recommended_name = sw2[0].get("code", ""), sw2[0].get("name", "")
    elif generic:
        recommended, recommended_name = generic[0].get("code", ""), generic[0].get("name", "")

    warnings = []
    if not sw1:
        warnings.append("无申万一级板块命中，已回退申万二级/概念板块（降级层级见 recommended 的 category）")
    if not sec_cands:
        warnings.append("未找到板块候选，可按降级协议改用指数成分股近似")
    if not idx_cands:
        warnings.append("未找到指数候选")

    evidence = [
        Evidence(
            source_id="WESTOCK_DATA",
            source_type="external_api",
            locator=f"sector search {query.keyword} --scope industry_list_sw1 --limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
        ),
        Evidence(
            source_id="WESTOCK_DATA",
            source_type="external_api",
            locator=f"sector search {query.keyword} --scope industry_list_sw2 --limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
        ),
        Evidence(
            source_id="WESTOCK_DATA",
            source_type="external_api",
            locator=f"search {query.keyword} --type sector --limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
        ),
        Evidence(
            source_id="WESTOCK_DATA",
            source_type="external_api",
            locator=f"search {query.keyword} --type index --limit {query.limit}",
            query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
        ),
    ]

    result = SectorLocateResult(
        sectors=sec_cands, indices=idx_cands,
        recommended=recommended, recommended_name=recommended_name,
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
