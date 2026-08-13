"""calc-insurance-metrics 测试：正常 / 覆盖等级 / 数据缺失 / 参数错误。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.calc_insurance_metrics import CalcInsuranceMetricsTool  # noqa: E402


def _stocks():
    return [
        {"code": "a", "total_market_cap": 100, "dividend_ratio_ttm": 5.0, "pb_ratio": 0.6},
        {"code": "b", "total_market_cap": 100, "dividend_ratio_ttm": 7.0, "pb_ratio": 1.2},
    ]


def test_normal():
    r = json.loads(CalcInsuranceMetricsTool().call({"stocks": _stocks(), "insurance_cost": 1.4}))
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    assert d["weighted_dividend_yield"] == 6.0
    assert d["break_net_ratio"] == 50.0
    assert d["dividend_coverage"] == round(6.0 / 1.4, 2)
    assert d["coverage_level"] == "强覆盖"
    assert r["evidence"][0]["source_id"] == "LOCAL_CALC"


def test_weak_coverage():
    r = json.loads(CalcInsuranceMetricsTool().call({"stocks": _stocks(), "insurance_cost": 5.0}))
    assert r["data"]["dividend_coverage"] == 1.2
    assert r["data"]["coverage_level"] == "可覆盖"


def test_boundary_strong():
    r = json.loads(CalcInsuranceMetricsTool().call({"stocks": _stocks(), "insurance_cost": 4.0}))
    assert r["data"]["dividend_coverage"] == 1.5
    assert r["data"]["coverage_level"] == "强覆盖", "≥1.5x 应判强覆盖（SKILL.md 口径）"


def test_insufficient_coverage():
    r = json.loads(CalcInsuranceMetricsTool().call({"stocks": _stocks(), "insurance_cost": 8.0}))
    assert r["data"]["coverage_level"] == "不足"


def test_missing_data():
    r = json.loads(CalcInsuranceMetricsTool().call({
        "stocks": [{"code": "a", "total_market_cap": None, "dividend_ratio_ttm": None, "pb_ratio": None}],
        "insurance_cost": 1.4,
    }))
    assert r["status"] == "success"
    assert r["data"]["coverage_level"] == "数据不足"
    assert r["data"]["n_valid_yield"] == 0


def test_param_error():
    r = json.loads(CalcInsuranceMetricsTool().call({"stocks": [], "insurance_cost": 1.4}))
    assert r["status"] == "error"


if __name__ == "__main__":
    test_normal()
    test_weak_coverage()
    test_insufficient_coverage()
    test_missing_data()
    test_param_error()
    print("calc-insurance-metrics: 5 项测试全部通过")
