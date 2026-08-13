"""financial-metrics 测试：正常 / 字段计算 / 参数错误 / 边界。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.financial_metrics import FinancialMetricsTool  # noqa: E402


def _call(payload) -> dict:
    return json.loads(FinancialMetricsTool().call(payload))


def test_normal():
    r = _call({"codes": ["sh600036"]})
    assert r["status"] == "success", r.get("error")
    row = r["data"]["rows"][0]
    assert row["code"] == "sh600036"
    assert row["report_date"]
    # ROE/负债率应算得出来（招行数据齐全）
    assert row["roe_ttm_pct"] is not None and row["roe_ttm_pct"] > 0
    assert row["debt_ratio_pct"] is not None and row["debt_ratio_pct"] > 80  # 银行高负债特征
    # EPS_TTM 推算口径：应为正值，且明显大于最新报告期 BasicEPS 累计值（Q1 未年化）
    assert row["eps"] is not None and row["eps"] > 0
    assert row["eps_basic"] is not None
    assert row["eps"] > row["eps_basic"], f"EPS_TTM={row['eps']} 应大于 BasicEPS 累计值 {row['eps_basic']}"
    assert r["evidence"][0]["source_id"] == "WESTOCK_DATA"


def test_multi_codes():
    r = _call({"codes": ["sh600036", "sh601398"]})
    assert r["status"] == "success"
    assert len(r["data"]["rows"]) == 2


def test_param_error():
    r = _call({"codes": []})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_num_bounds():
    r = _call({"codes": ["sh600036"], "num": 0})
    assert r["status"] == "error"
    r = _call({"codes": ["sh600036"], "num": 20})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_normal()
    test_multi_codes()
    test_param_error()
    test_num_bounds()
    print("financial-metrics: 4 项测试全部通过")
