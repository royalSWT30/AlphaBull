"""memo-builder 测试：通过(含传导+配置建议) / 准入不通过 / 数据不足 / 空池warning / 缺指引warning / 参数错误 6 类场景。"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.memo_builder import MemoBuilderTool

TOOL = MemoBuilderTool()


def _overview(**overrides):
    base = {
        "sector_code": "pt01801780",
        "index_name": "中证银行",
        "pool_size": 42,
        "weighted_dividend_yield": 4.29,
        "break_net_ratio": 100.0,
        "dividend_coverage": 2.9,
        "coverage_level": "强覆盖",
        "weighted_pe": 6.05,
        "weighted_pb": 0.5,
        "top10_concentration": 85.0,
        "gate_signal": "通过",
        "gate_reason": "红利覆盖率 2.9x 强覆盖，破净 100%，值得配置",
        "overview_points": ["红利覆盖率 2.90x：股息现金流覆盖成本 2.9 倍，正利差 2.81pct"],
        "risks": ["净息差持续收窄压制利润与分红能力"],
        "screening_constraints": ["单一个股集中度上限 10%"],
    }
    base.update(overrides)
    return base


def _pool_row(rank=1, code="600036", name="招商银行", **overrides):
    base = {
        "rank": rank, "code": code, "name": name, "tier": "standard",
        "price": 38.7, "pe_ttm": 6.47, "pb_ratio": 0.88,
        "dividend_ratio_ttm": 5.21, "market_cap": 9760.08, "amount": 21.59,
        "dividend_coverage": 3.72, "dividend_years": 5, "roe_ttm_pct": 11.8,
        "central_ssoe": True, "path": "行业池", "score": 87.87,
    }
    base.update(overrides)
    return base


def _brief():
    return {
        "div_yield_floor": 3.8,
        "pb_policy": "破净优先",
        "roe_floor": 9.0,
        "strictness": "精选",
        "exclusion_hints": ["拨备覆盖率<150% 的城商行"],
        "rules": [
            {"rule": "股息率下限", "threshold": "≥3.8%", "source": "2.1传导建议(0.9×加权4.2%)", "rationale": "覆盖强，个股可贴近行业中枢"},
            {"rule": "PB策略", "threshold": "破净优先不硬卡", "source": "2.1传导建议", "rationale": "破净率100%，硬卡PB<1等于没得选"},
            {"rule": "ROE下限", "threshold": "≥9%", "source": "用户硬约束", "rationale": "保险资金低风险容忍"},
        ],
    }


def _advice():
    return {
        "layering": ["红利ETF打底 60%", "蓝筹档个股增强 30%", "标准档卫星 10%"],
        "position_cap": "单只首档 ≤5%，行业合计 ≤15%",
        "rebalance_trigger": "按股息率季度重排，偏离±20% 触发",
        "advice_points": ["优先配置汇金/财政部持股的蓝筹档标的"],
    }


_UNSET = object()


def _query(overview=None, pool=None, rejected=None, brief=_UNSET, advice=_UNSET, **extra):
    q = {
        "sector_name": "银行",
        "date": "2026-08-12",
        "insurance_cost": 1.48,
        "overview": overview or _overview(),
        "transmission_brief": _brief() if brief is _UNSET else brief,
        "pool": pool if pool is not None else [_pool_row(1), _pool_row(2, "601998", "中信银行", score=86.27)],
        "rejected": rejected if rejected is not None else [{"name": "交通银行", "code": "sh601328", "reason": "ROE 7.47% < 7.5%（蓝筹档线）"}],
        "allocation_advice": _advice() if advice is _UNSET else advice,
    }
    q.update(extra)
    return q


def _call(params):
    return json.loads(TOOL.call(json.dumps(params)))


def test_full_report_pass():
    """通过场景：4 章齐全，传导衔接+配置建议渲染，文件名=报告。"""
    with tempfile.TemporaryDirectory() as td:
        r = _call(_query(output_dir=td))
        assert r["status"] == "success", r.get("error")
        d = r["data"]
        assert d["conclusion"] == "值得配置"
        assert d["pool_count"] == 2
        assert os.path.exists(d["file"])
        content = open(d["file"], encoding="utf-8").read()
        # 4 章标题
        for sec in ["一、结论先行", "二、行业判断", "三、选股方案", "四、配置建议与风险跟踪"]:
            assert sec in content, f"缺少章节: {sec}"
        # 传导衔接在第二章结尾
        assert "从行业结论到筛选规则" in content
        assert "股息率下限" in content and "2.1传导建议" in content
        # 第三章先规则后标的
        assert "### 1. 选股规则" in content
        assert "### 2. 选出的标的" in content
        # 配置建议在第四章
        assert "红利ETF打底" in content
        assert "再平衡" in content
        # 剔除只一句汇总，不渲染明细表
        assert "未通过初筛" in content
        assert "被剔除标的与留痕" not in content  # 旧章节名不应出现
        # 候选标的
        assert "招商银行" in content and "中信银行" in content
        assert r["evidence"][0]["source_id"] == "LOCAL_CALC"
        # 文件名含"报告"
        assert "行业配置建议报告" in d["file"]


def test_blocked_gate_no_pool():
    """准入不通过场景：结论=不建议配置，不生成第三章，仍出配置建议(不通过)+风险。"""
    with tempfile.TemporaryDirectory() as td:
        ov = _overview(gate_signal="不通过", gate_reason="红利覆盖率 0.8x < 1.0x，现金流不足以覆盖资金成本",
                       dividend_coverage=0.8, coverage_level="不足")
        r = _call(_query(overview=ov, pool=[], rejected=[], output_dir=td))
        assert r["status"] == "success"
        assert r["data"]["conclusion"] == "不建议配置"
        assert r["data"]["pool_count"] == 0
        content = open(r["data"]["file"], encoding="utf-8").read()
        assert "## 三、选股方案" not in content
        assert "不建议配置" in content
        assert "配置准入不通过，不建议配置" in content


def test_data_insufficient():
    ov = _overview(gate_signal="数据不足", dividend_coverage=None, coverage_level="数据不足",
                   weighted_dividend_yield=None, break_net_ratio=None)
    with tempfile.TemporaryDirectory() as td:
        r = _call(_query(overview=ov, pool=[], output_dir=td))
        assert r["data"]["conclusion"] == "数据不足，需人工确认"


def test_empty_pool_warning():
    """配置准入通过但候选池空 → warning 提示。"""
    with tempfile.TemporaryDirectory() as td:
        r = _call(_query(pool=[], output_dir=td))
        assert r["status"] == "success"
        assert any("候选池为空" in w for w in r["warnings"])


def test_missing_brief_warning():
    """未提供 transmission_brief → warning（传导衔接将为空）。"""
    with tempfile.TemporaryDirectory() as td:
        r = _call(_query(brief=None, output_dir=td))
        assert r["status"] == "success"
        assert any("transmission_brief" in w for w in r["warnings"])


def test_param_error():
    r = _call({"sector_name": ""})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


if __name__ == "__main__":
    test_full_report_pass()
    test_blocked_gate_no_pool()
    test_data_insufficient()
    test_empty_pool_warning()
    test_missing_brief_warning()
    test_param_error()
    print("memo-builder: 6 项测试全部通过")
