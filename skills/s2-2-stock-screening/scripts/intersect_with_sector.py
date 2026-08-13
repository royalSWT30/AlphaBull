#!/usr/bin/env python3
"""板块交集收敛（2.2 skill 内部脚本，原 intersect-with-sector 下沉版）。

为什么需要：strategy/ranking 是全市场扫描器（--universe 板块过滤实测未生效），
必须用「全市场筛出的候选 ∪ 各路径候选」∩「板块成分清单」把结果收敛到目标行业。

计算：
1. 各路径候选先做并集去重（同代码多路径命中 → 合并，记入选路径列表）；
2. 与板块成分清单（code 集合）取交集；
3. 输出交集内候选 + 每只的入选路径标记 + 总候选数。

调用方式（Agent 在 2.2 内用 Bash 执行，不注册为 tool）：
    python scripts/intersect_with_sector.py --json '{"paths": [...], "sector_stocks": [...]}'
或 stdin 传入 JSON。输出标准结果包 JSON。

证据策略：纯本地计算，evidence 声明 LOCAL_CALC + 输入来源说明（透传原则）。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402

TOOL_ID = "intersect-with-sector"
VERSION = "1.0.0"


class PathCandidates(BaseModel):
    path: str = Field(..., description="路径标识，如 A（高股息）/ B（PB-ROE）/ C（低估值排行）")
    items: list[dict] = Field(..., description="该路径候选：{code, name, ...}（估值字段可选，交集只用 code）")


class IntersectWithSectorQuery(BaseModel):
    paths: list[PathCandidates] = Field(..., min_length=1, description="各路径候选集（来自 market_scan 脚本的 strategy/ranking/label 输出）")
    sector_stocks: list[dict] = Field(..., min_length=1, description="板块成分清单：{code, name}（来自 sector-constituents）")
    min_hits: int = Field(1, ge=1, le=10, description="最少入选路径数（默认 1=任一路径命中即可）")


class IntersectRow(BaseModel):
    code: str = Field(..., description="证券代码")
    name: str = Field("", description="证券名称（优先取板块成分名）")
    paths: list[str] = Field(..., description="命中的入选路径列表（多路径命中加分）")
    n_paths: int = Field(..., description="命中路径数")


class IntersectWithSectorResult(BaseModel):
    intersected: list[IntersectRow] = Field(..., description="交集收敛后的候选（已在目标板块内）")
    count: int = Field(..., description="交集候选数")
    excluded: list[dict] = Field(default_factory=list, description="全市场命中但不在板块内的候选（code/name/原因=不在板块成分）")
    excluded_count: int = Field(0, description="被板块剔除的候选数")


def run(params: dict) -> dict:
    """纯本地交集收敛，返回标准结果包 dict。"""
    try:
        query = IntersectWithSectorQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    warnings = []

    # 1. 并集去重：code -> {paths: set, name: 优先非空}
    union: dict[str, dict] = {}
    for pc in query.paths:
        for item in pc.items:
            code = item.get("code")
            if not code:
                continue
            entry = union.setdefault(code, {"paths": set(), "name": ""})
            entry["paths"].add(pc.path)
            if not entry["name"] and item.get("name"):
                entry["name"] = item["name"]

    # 2. 板块成分 code 集合（code 去空格/前缀规范化）
    sector_codes = {str(s.get("code", "")).strip() for s in query.sector_stocks if s.get("code")}
    sector_names = {str(s.get("code", "")).strip(): str(s.get("name", "")) for s in query.sector_stocks if s.get("code")}

    # 3. 交集
    intersected, excluded = [], []
    for code, entry in union.items():
        paths = sorted(entry["paths"])
        if code in sector_codes and len(paths) >= query.min_hits:
            name = entry["name"] or sector_names.get(code, "")
            intersected.append(IntersectRow(code=code, name=name, paths=paths, n_paths=len(paths)))
        else:
            reason = "不在板块成分" if code not in sector_codes else f"命中路径数{len(paths)}<{query.min_hits}"
            excluded.append({"code": code, "name": entry["name"], "reason": reason})

    if not intersected:
        warnings.append(
            f"交集为空：全市场候选 {len(union)} 只，板块成分 {len(sector_codes)} 只，无一命中。"
            f"可能行业范围过窄或 Q2 阈值档过严，建议放宽一档重跑（SKILL.md 放宽协议）"
        )

    evidence = [Evidence(
        source_id="LOCAL_CALC",
        source_type="local_calc",
        locator=f"输入路径 {len(query.paths)} 组候选共 {len(union)} 只（去重）+ 板块成分 {len(sector_codes)} 只",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.2 skill 脚本）",
    )]

    result = IntersectWithSectorResult(
        intersected=intersected,
        count=len(intersected),
        excluded=excluded,
        excluded_count=len(excluded),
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
