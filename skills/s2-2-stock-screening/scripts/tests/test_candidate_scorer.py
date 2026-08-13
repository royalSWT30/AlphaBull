"""candidate-scorer 测试：评分排序 / 权重可配 / 加分项 / 参数错误。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from candidate_scorer import run  # noqa: E402


def _call(payload) -> dict:
    return run(payload)


def _cand(**kw):
    base = {"code": "sh601398", "name": "工商银行", "dividend_ratio_ttm": 5.2, "roe_ttm_pct": 10.5,
            "pb_ratio": 0.6, "total_market_cap": 22000, "is_central_ssoe": True, "paths": ["A", "B"]}
    base.update(kw)
    return base


def test_ranking():
    r = _call({"candidates": [_cand(), _cand(code="sh600036", name="招商银行", dividend_ratio_ttm=3.0, roe_ttm_pct=15.0, pb_ratio=1.2, total_market_cap=11000, is_central_ssoe=False, paths=["A"])]})
    assert r["status"] == "success", r.get("error")
    assert len(r["data"]["ranked"]) == 2
    # 工商银行（高股息+央企+多路径）应排第一
    assert r["data"]["ranked"][0]["code"] == "sh601398"


def test_scores_range():
    r = _call({"candidates": [_cand()]})
    row = r["data"]["ranked"][0]
    assert 0 <= row["score"] <= 130  # 100 分基础 + 加分上限
    assert row["factor_scores"]["dividend"] >= 0
    assert row["bonuses"]["central_ssoe"] == 5.0
    assert row["bonuses"]["multi_path"] == 3.0  # 2 条路径 → 仅第 2 条起加分 1×3


def test_multi_path_bonus_only_second_path_onward():
    """多路径加分语义：单路径不加分；第 2 条起每条 +3，封顶 +9。"""
    base = {"dividend_ratio_ttm": 5.2, "roe_ttm_pct": 10.5, "pb_ratio": 0.6,
            "total_market_cap": 22000, "is_central_ssoe": False}
    cases = [
        (["行业池"], 0.0),      # 单路径（行业池范式默认形态）不加分
        ([], 0.0),              # 空路径不加分
        (["A", "B"], 3.0),      # 2 路径 → 1×3
        (["A", "B", "C"], 6.0),  # 3 路径 → 2×3
        (["A", "B", "C", "D"], 9.0),  # 4 路径 → 3×3 封顶
        (["A", "B", "C", "D", "E"], 9.0),  # 5 路径仍封顶 9
    ]
    for paths, expect in cases:
        cand = dict(base, code=f"sh60{len(paths)}01", name=f"测试{len(paths)}", paths=paths)
        r = _call({"candidates": [cand]})
        row = r["data"]["ranked"][0]
        got = row["bonuses"].get("multi_path", 0.0)  # 加分项为 0 时不写入 key
        assert got == expect, f"paths={paths} 期望 {expect} 实得 {got}"


def test_custom_weights():
    r = _call({"candidates": [_cand(), _cand(code="sh600036", name="招商银行", dividend_ratio_ttm=3.0, roe_ttm_pct=15.0, pb_ratio=1.2, total_market_cap=11000, is_central_ssoe=False, paths=["A"])],
               "weights": {"dividend": 0.1, "roe": 0.7, "valuation": 0.1, "market_cap": 0.1}})
    # ROE 权重极高 → 招行（ROE 15）应第一
    assert r["data"]["ranked"][0]["code"] == "sh600036"
    assert r["data"]["weights"] == {"dividend": 0.1, "roe": 0.7, "valuation": 0.1, "market_cap": 0.1}


def test_top_n():
    r = _call({"candidates": [_cand(), _cand(code="sh600036", name="招商银行")], "top_n": 1})
    assert len(r["data"]["ranked"]) == 1


def test_param_error():
    r = _call({"candidates": []})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


if __name__ == "__main__":
    test_ranking()
    test_scores_range()
    test_custom_weights()
    test_top_n()
    test_param_error()
    test_multi_path_bonus_only_second_path_onward()
    print("candidate-scorer: 6 项测试全部通过")
