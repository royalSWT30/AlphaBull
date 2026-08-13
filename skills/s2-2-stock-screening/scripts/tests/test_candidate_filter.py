"""candidate-filter 测试：通过 / 各阈值剔除 / 数据缺失纪律 / ROE 门槛与放宽 / 参数错误。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from candidate_filter import run  # noqa: E402


def _call(payload) -> dict:
    return run(payload)


def _good_candidate(**kw):
    base = {"code": "sh601398", "name": "工商银行", "dividend_ratio_ttm": 5.2, "pe_ratio": 5.8,
            "pb_ratio": 0.6, "total_market_cap": 22000, "amount": 2.4e9, "paths": ["A"],
            "roe_ttm_pct": 10.0, "enterprise_type": "商业银行"}
    base.update(kw)
    return base


def test_pass():
    r = _call({"candidates": [_good_candidate()], "insurance_cost": 1.4})
    assert r["status"] == "success"
    assert r["data"]["n_passed"] == 1
    assert r["data"]["n_rejected"] == 0
    assert any("股息覆盖率" in reason for reason in r["data"]["passed"][0]["reasons"])


def test_low_dividend():
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=2.0)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert "股息率" in r["data"]["rejected"][0]["reasons"][0]


def test_low_coverage():
    # 股息 2.5% / 成本 2.0 = 1.25 < 1.5
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=2.5)], "insurance_cost": 2.0})
    assert r["data"]["n_passed"] == 0
    assert any("覆盖率" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_missing_data_strict():
    # 股息率缺失 → 不通过（初检纪律）
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=None)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("数据缺失" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_pe_ceiling():
    r = _call({"candidates": [_good_candidate(pe_ratio=15.0)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("PE" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_roe_below_standard():
    # 非放宽行业（enterprise_type 不含 银行/保险/公用），ROE 7.0 < 8.0 → 剔除
    r = _call({"candidates": [_good_candidate(roe_ttm_pct=7.0, enterprise_type="房地产开发")], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("ROE 7.0% < 8.0%" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_roe_relaxed_bank():
    # 商业银行命中放宽名单，ROE 7.0 ≥ 6.0 → 通过（标注放宽线）
    r = _call({"candidates": [_good_candidate(roe_ttm_pct=7.0, enterprise_type="商业银行")], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 1


def test_roe_below_relaxed_line():
    # 银行但 ROE 5.5 < 6.0 放宽线 → 剔除
    r = _call({"candidates": [_good_candidate(roe_ttm_pct=5.5, enterprise_type="商业银行")], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("ROE 5.5% < 6.0%（行业放宽线）" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_roe_missing():
    # ROE 缺失 → 降级协议从严剔除
    r = _call({"candidates": [_good_candidate(roe_ttm_pct=None)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("ROE 数据缺失" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_roe_disabled():
    # min_roe=None → 不检查 ROE
    r = _call({"candidates": [_good_candidate(roe_ttm_pct=1.0)], "insurance_cost": 1.4, "min_roe": None})
    assert r["data"]["n_passed"] == 1


def test_bluechip_tier_pass():
    # 蓝筹档：汇金标签 + 市值 2.2万亿 → 股息率线 3.5% / ROE 线 7.5%
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=3.8, roe_ttm_pct=7.9, is_bluechip=True)],
               "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 1
    assert any("蓝筹档" in reason for reason in r["data"]["passed"][0]["reasons"])


def test_bluechip_tier_requires_cap():
    # 市值 < 5000亿 → 蓝筹档不生效，股息率 3.8 < 4.0 按标准档剔除
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=3.8, total_market_cap=3000, is_bluechip=True)],
               "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("股息率" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_bluechip_tier_requires_flag():
    # 市值达标但无汇金/财政部标签 → 蓝筹档不生效，3.8 < 4.0 剔除
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=3.8, roe_ttm_pct=7.9)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 0
    assert any("股息率" in reason for reason in r["data"]["rejected"][0]["reasons"])


def test_avg_dividend_fallback():
    # TTM 缺失但 5 年均值存在 → 用年均判定
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=None, avg_dividend_ratio=4.5)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 1


def test_avg_dividend_max():
    # 双口径取较高者：TTM 3.9 + 年均 4.2 → 有效 4.2 ≥ 4.0 通过
    r = _call({"candidates": [_good_candidate(dividend_ratio_ttm=3.9, avg_dividend_ratio=4.2)], "insurance_cost": 1.4})
    assert r["data"]["n_passed"] == 1


def test_param_error():
    r = _call({"candidates": [], "insurance_cost": 1.4})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


if __name__ == "__main__":
    test_pass()
    test_low_dividend()
    test_low_coverage()
    test_missing_data_strict()
    test_pe_ceiling()
    test_roe_below_standard()
    test_roe_relaxed_bank()
    test_roe_below_relaxed_line()
    test_roe_missing()
    test_roe_disabled()
    test_bluechip_tier_pass()
    test_bluechip_tier_requires_cap()
    test_bluechip_tier_requires_flag()
    test_avg_dividend_fallback()
    test_avg_dividend_max()
    test_param_error()
    print("candidate-filter: 16 项测试全部通过")
