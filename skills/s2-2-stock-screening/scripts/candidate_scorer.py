#!/usr/bin/env python3
"""候选池加权评分（2.2 skill 内部脚本，原 candidate-scorer 下沉版）。

按用户确认的权重对通过初检的候选评分排序（SKILL.md Step 1 Q4 / Step 5 权重交互）：
- 标准权重（默认）：股息率 40% + ROE 25% + 估值吸引力 20%（PB 越低分越高）+ 市值 15%
- 加分项：央企/国企 +5（保险资金偏好）、多路径命中 +3/条（最多 +9）
- 输出 Top N 候选池（评分降序）

评分算法（各因子归一化到 0-100，再按权重加权）：
- 股息率分 = min(股息率 / 基准股息率, 1.0) * 100（基准默认 5%）
- ROE 分 = min(ROE / 基准ROE, 1.0) * 100（基准默认 15%）
- 估值分 = 100 * (1 - min(PB / 基准PB, 1.0))（基准默认 1.5，PB 越低分越高；破净 0.5 → 66 分）
- 市值分 = 100 * min(市值 / 基准市值, 1.0)（基准默认 2000 亿）

调用方式（Agent 在 2.2 内用 Bash 执行，不注册为 tool）：
    python scripts/candidate_scorer.py --json '{"candidates": [...], "top_n": 12}'
或 stdin 传入 JSON。输出标准结果包 JSON。

证据策略：纯本地计算，LOCAL_CALC 透传。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402

TOOL_ID = "candidate-scorer"
VERSION = "1.0.0"


class ScoredInput(BaseModel):
    code: str = Field(..., description="证券代码，如 sh601398")
    name: str = Field("", description="证券名称")
    dividend_ratio_ttm: float | None = Field(None, description="股息率 TTM（%）")
    roe_ttm_pct: float | None = Field(None, description="ROE TTM（%），来自 financial-metrics")
    pb_ratio: float | None = Field(None, description="市净率（倍）")
    total_market_cap: float | None = Field(None, description="总市值（亿）")
    is_central_ssoe: bool = Field(False, description="是否央企/国企（+5 分），来自 label-scan 或人工标注")
    paths: list[str] = Field(default_factory=list, description="入选路径列表（多路径 +3/条）")


class ScorerQuery(BaseModel):
    candidates: list[ScoredInput] = Field(..., min_length=1, description="通过初检的候选（来自 candidate_filter 脚本）")
    top_n: int = Field(12, ge=1, le=30, description="输出 Top N，默认 12")
    weights: dict = Field(
        default_factory=lambda: {"dividend": 0.40, "roe": 0.25, "valuation": 0.20, "market_cap": 0.15},
        description="权重方案 {dividend, roe, valuation, market_cap}，默认标准权重",
    )
    benchmark_dividend: float = Field(5.0, gt=0, description="股息率满分基准（%），默认 5")
    benchmark_roe: float = Field(15.0, gt=0, description="ROE 满分基准（%），默认 15")
    benchmark_pb: float = Field(1.5, gt=0, description="PB 满分基准（倍），默认 1.5")
    benchmark_market_cap: float = Field(2000.0, gt=0, description="市值满分基准（亿），默认 2000")


class ScoredRow(BaseModel):
    code: str = Field(..., description="证券代码")
    name: str = Field("", description="证券名称")
    score: float = Field(..., description="综合评分（0-100+加分）")
    factor_scores: dict = Field(default_factory=dict, description="各因子得分 {dividend, roe, valuation, market_cap}（0-100）")
    bonuses: dict = Field(default_factory=dict, description="加分明细 {central_ssoe, multi_path}")


class ScorerResult(BaseModel):
    ranked: list[ScoredRow] = Field(..., description="评分降序候选（截取 top_n）")
    total_scored: int = Field(..., description="参与评分的候选数")
    weights: dict = Field(default_factory=dict, description="使用的权重方案")


def run(params: dict) -> dict:
    """纯本地评分，返回标准结果包 dict。"""
    try:
        query = ScorerQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    warnings = []
    w = query.weights

    def clip(v: float) -> float:
        return max(0.0, min(100.0, v))

    ranked = []
    for c in query.candidates:
        factors = {}
        factors["dividend"] = clip(c.dividend_ratio_ttm / query.benchmark_dividend * 100) if c.dividend_ratio_ttm is not None else 0.0
        factors["roe"] = clip(c.roe_ttm_pct / query.benchmark_roe * 100) if c.roe_ttm_pct is not None else 0.0
        factors["valuation"] = clip(100 * (1 - min(c.pb_ratio / query.benchmark_pb, 1.0))) if c.pb_ratio is not None else 0.0
        factors["market_cap"] = clip(c.total_market_cap / query.benchmark_market_cap * 100) if c.total_market_cap is not None else 0.0

        weighted = (
            w.get("dividend", 0.40) * factors["dividend"]
            + w.get("roe", 0.25) * factors["roe"]
            + w.get("valuation", 0.20) * factors["valuation"]
            + w.get("market_cap", 0.15) * factors["market_cap"]
        )

        bonuses = {}
        bonus_total = 0.0
        if c.is_central_ssoe:
            bonuses["central_ssoe"] = 5.0
            bonus_total += 5.0
        if c.paths:
            # 多路径加分：第 2 条起 +3/条，上限 +9（单路径不算多路径，不加分）
            path_bonus = min(max(0, len(c.paths) - 1) * 3.0, 9.0)
            if path_bonus > 0:
                bonuses["multi_path"] = path_bonus
                bonus_total += path_bonus

        score = round(weighted + bonus_total, 2)
        ranked.append(ScoredRow(code=c.code, name=c.name, score=score, factor_scores=factors, bonuses=bonuses))

    ranked.sort(key=lambda r: r.score, reverse=True)
    top = ranked[:query.top_n]

    if not ranked:
        warnings.append("无候选可评分（上游 candidate_filter 未产出通过标的）")

    evidence = [Evidence(
        source_id="LOCAL_CALC",
        source_type="local_calc",
        locator=f"输入候选 {len(query.candidates)} 只 + 权重 {w}",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.2 skill 脚本）",
    )]

    result = ScorerResult(ranked=top, total_scored=len(ranked), weights=w)
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
