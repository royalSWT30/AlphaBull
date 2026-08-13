"""S2 父层编排 e2e 验证——**每日拉取真实数据**，不硬编码。

流程（对应 s2-industry-panorama SKILL.md 父层 Step 1→4）：
    Step 0 任务设定（模拟人机交互确认行业/资金成本）
    Step 1 调 2.1：run_21_market_overview.py main() → 实时 overview（含配置准入结论）
    Step 2 配置准入判断 + 信息提取构造筛选指引（build_transmission_brief，启发式规则）
    Step 3 配置准入通过 → 调 2.2：e2e_22_validation.py main(insurance_cost, sector_code) → 实时候选池
         配置准入不通过/数据不足 → 不调 2.2，pool 置空走 memo-builder 降级（结论「不建议配置/需人工确认」）
    Step 4 配置建议生成（build_allocation_advice）+ memo-builder 报告组装 + 内容验证

数据流：2.1 实时 → 父层信息提取 → 2.2 实时 → 父层配置建议 → 报告。全程无写死数据，
保险资金成本来自当日 SHIBOR 1Y（macro_indicator），候选池来自当日行情/分红/财务。

验证点：
1. 报告 4 章齐全（结论先行/行业判断含传导/选股方案先规则后标的/配置建议与风险跟踪）
2. 传导衔接在第二章结尾（规则表带 source 和 rationale）
3. 第三章先规则后标的
4. 配置建议在第四章（分层/仓位/再平衡）
5. 剔除只一句汇总，不渲染明细
6. 文件名 = S2-行业配置建议报告
"""

import json
import os
import sys
from datetime import date

TOOLS = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, TOOLS)                      # 让 common 包可被找到
sys.path.insert(0, os.path.join(TOOLS, "memo-builder"))
sys.path.insert(0, os.path.join(TOOLS, "scripts"))  # run_21 / e2e_22 编排脚本（真实拉取）

from src.memo_builder import MemoBuilderTool
import run_21_market_overview as run21
import e2e_22_validation as run22

KEYWORD = "银行"              # 行业关键词：换行业只改这里（与 2.1/2.2 一致）
TODAY = date.today().strftime("%Y-%m-%d")


def build_transmission_brief(overview: dict) -> dict:
    """父层 Step 2b：从 overview 提取并构造筛选指引（按 SKILL.md 启发式规则）。"""
    wdy = overview["weighted_dividend_yield"]
    coverage = overview["dividend_coverage"]
    break_net = overview["break_net_ratio"]
    coverage_level = overview["coverage_level"]

    # div_yield_floor: 强覆盖→0.9×加权；可覆盖→1.1×加权
    if coverage_level == "强覆盖":
        div_floor = round(0.9 * wdy, 2)
        div_source = f"2.1传导建议(0.9×加权{wdy}%)"
        div_rationale = "覆盖强，个股可贴近行业中枢"
    else:
        div_floor = round(1.1 * wdy, 2)
        div_source = f"2.1传导建议(1.1×加权{wdy}%)"
        div_rationale = "覆盖边缘，宁缺毋滥"

    # pb_policy
    if break_net is not None and break_net >= 50:
        pb_policy = "破净优先"
        pb_source = "2.1传导建议"
        pb_rationale = f"破净率{break_net:.0f}%，硬卡PB<1等于没得选"
    else:
        pb_policy = "硬卡PB<1.2"
        pb_source = "2.1传导建议"
        pb_rationale = f"破净率{break_net if break_net is not None else '数据缺'}%，须硬卡估值"

    # strictness
    strictness = "精选" if (coverage is not None and coverage >= 1.5 and break_net is not None and break_net >= 50) else "广覆盖"

    # exclusion_hints: 从 risks 转化（换行业自动适配，不再写死银行文案）
    hints = []
    for r in (overview.get("risks") or [])[:2]:
        t = r.split("：")[0].strip()
        hints.append(f"排除{t}相关的存疑标的")
    if not hints:
        hints = ["排除资产质量存疑、分红可持续性差的标的"]
    exclusion_hints = hints[:3]

    rules = [
        {"rule": "股息率下限", "threshold": f"≥{div_floor}%", "source": div_source, "rationale": div_rationale},
        {"rule": "PB策略", "threshold": pb_policy, "source": pb_source, "rationale": pb_rationale},
        {"rule": "ROE下限", "threshold": "≥8%（银行/公用事业放宽至6%）", "source": "用户硬约束", "rationale": "保险资金低风险容忍"},
        {"rule": "股息覆盖率", "threshold": "≥1.5x", "source": "行业惯例", "rationale": "绝对收益底线"},
        {"rule": "流动性", "threshold": "市值≥100亿 且 日均成交≥1亿", "source": "用户硬约束", "rationale": "保险资金承接力与退出流动性"},
        {"rule": "排除条件", "threshold": "；".join(exclusion_hints), "source": "2.1风险点传导", "rationale": "第二章识别的行业风险"},
    ]

    return {
        "div_yield_floor": div_floor,
        "pb_policy": pb_policy,
        "roe_floor": 8.0,
        "strictness": strictness,
        "exclusion_hints": exclusion_hints,
        "rules": rules,
    }


def build_allocation_advice(pool: list, overview: dict) -> dict:
    """父层 Step 4a：基于候选池 + 行业判断生成配置建议。"""
    bluechip = [r for r in pool if r.get("tier") == "bluechip"]
    bluechip_names = "、".join(r["name"] for r in bluechip) or "—"
    top3 = "、".join(r["name"] for r in pool[:3])

    return {
        "layering": [
            "红利ETF/红利指数打底 50%（获取行业平均股息率，降低个股风险）",
            f"蓝筹档个股增强 35%（{bluechip_names}——超大盘央企，类固收稳定性）",
            f"标准档卫星 15%（{top3}等高股息标的，提升组合股息率）",
        ],
        "position_cap": "单只首档 ≤5%，行业合计 ≤15%（保险资管常规约束）",
        "rebalance_trigger": "按股息率季度重排，偏离±20% 触发再平衡",
        "advice_points": [
            "优先配置汇金/财政部持股的蓝筹档标的（分红确定性强）",
            "关注净息差拐点作为加减仓信号（净息差企稳→加仓，持续收窄→减仓）",
            "分批建仓降低择时风险（建议 3 个月内分 3 批完成首档配置）",
            f"组合分散度控制：top10 集中度 {overview.get('top10_concentration', 0):.0f}%，单只持仓不超过组合 5%",
        ],
    }


def main():
    print("#" * 72)
    print(f"# S2 父层编排 e2e：行业配置建议报告（{KEYWORD}，每日拉取真实数据 {TODAY}）")
    print("# 5 步：任务设定 → 调2.1(实时) → 信息提取构造指引 → 调2.2(实时) → 配置建议+报告组装")
    print("#" * 72)

    # ---- Step 0 任务设定（模拟确认） ----
    print("\n=== Step 0 · 任务设定（模拟 AskUserQuestion 确认）===")
    print(f"  → 行业={KEYWORD} | TopN=12 | 资金成本=2.1 实时（SHIBOR 1Y）")

    # ---- Step 1 调 2.1（真实拉取：板块定位/行情/宏观/资金适配/配置准入） ----
    print("\n=== Step 1 · 调 2.1 行业画像（真实拉取）===")
    overview = run21.main()
    print(f"  → gate_signal={overview['gate_signal']} | 覆盖率={overview['dividend_coverage']}x | "
          f"破净={overview['break_net_ratio']}% | 资金成本={overview['insurance_cost']}%")

    # ---- Step 2 配置准入判断 + 信息提取构造筛选指引 ----
    print("\n=== Step 2 · 配置准入判断 + 信息提取构造筛选指引（父层核心动作）===")
    brief = build_transmission_brief(overview)
    print(f"  → 配置准入={overview['gate_signal']}，进入信息提取")
    print(f"  → div_yield_floor={brief['div_yield_floor']}% | pb_policy={brief['pb_policy']} | strictness={brief['strictness']}")
    print(f"  → rules={len(brief['rules'])} 条 | exclusion_hints={brief['exclusion_hints']}")

    # ---- Step 3 调 2.2（真实拉取；准入不通过/数据不足 → 不调 2.2，走降级） ----
    if overview["gate_signal"] in ("不通过", "数据不足"):
        print(f"\n=== Step 3 · 配置准入为「{overview['gate_signal']}」→ 跳过 2.2 标的初筛，报告走降级（无候选池）===")
        pool, rejected = [], []
    else:
        print(f"\n=== Step 3 · 调 2.2 标的初筛（真实拉取，资金成本={overview['insurance_cost']}%）===")
        result = run22.main(
            insurance_cost=overview["insurance_cost"],
            sector_code=overview["sector_code"],
        )
        pool, rejected = result["pool"], result["rejected"]
        print(f"  → 候选池 {len(pool)} 只 | 剔除 {len(rejected)} 只")

    # ---- Step 4 配置建议生成 + 报告组装 ----
    print("\n=== Step 4 · 配置建议生成 + 报告组装（父层动作）===")
    advice = build_allocation_advice(pool, overview) if pool else None
    if advice:
        print(f"  → 分层策略 {len(advice['layering'])} 层")
        print(f"  → 仓位上限: {advice['position_cap']}")

    query = {
        "sector_name": KEYWORD,
        "date": TODAY,
        "insurance_cost": overview["insurance_cost"],
        "overview": overview,
        "transmission_brief": brief,
        "pool": pool,
        "rejected": rejected,
        "allocation_advice": advice,
        "output_dir": os.path.join(TOOLS, "outputs"),
    }

    r = json.loads(MemoBuilderTool().call(json.dumps(query)))
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    print(f"\n  → 报告已生成: {d['file']}")
    print(f"  → 结论: {d['conclusion']} | 候选池: {d['pool_count']} 只 | 章节: {d['sections']}")

    # ---- 验证报告内容 ----
    content = open(d["file"], encoding="utf-8").read()
    print("\n=== 验证报告内容 ===")
    checks = [
        ("4 章标题齐全", all(s in content for s in ["一、结论先行", "二、行业判断", "三、选股方案", "四、配置建议与风险跟踪"])),
        ("传导衔接在第二章结尾", "从行业结论到筛选规则" in content),
        ("规则表带来源", "2.1传导建议" in content and "用户硬约束" in content),
        ("第三章先规则后标的", "### 1. 选股规则" in content and "### 2. 选出的标的" in content),
        ("第三章含深度验证", "深度预警" in content and "深度验证明细" in content),
        ("配置建议在第四章", "红利ETF/红利指数打底" in content and "再平衡" in content),
        ("剔除只一句汇总", "未通过初筛" in content),
        ("旧章节名不出现", "被剔除标的与留痕" not in content and "## 四、图表" not in content),
        ("文件名=报告", "行业配置建议报告" in d["file"]),
    ]
    all_ok = True
    for name, ok in checks:
        status = "✓" if ok else "✗"
        print(f"  {status} {name}")
        if not ok:
            all_ok = False

    if r["warnings"]:
        print(f"\n  warnings: {r['warnings']}")

    print(f"\n{'='*72}")
    if all_ok:
        print("S2 父层编排 e2e: 全部验证通过 ✓（本次为真实数据，非硬编码）")
    else:
        print("S2 父层编排 e2e: 有验证项未通过 ✗")
    print(f"{'='*72}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
