"""dividend-history 测试：正常 / 可持续判定 / 参数错误 / 边界。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.dividend_history import DividendHistoryTool  # noqa: E402


def _call(payload) -> dict:
    return json.loads(DividendHistoryTool().call(payload))


def test_normal():
    r = _call({"codes": ["sh600036"], "years": 5})
    assert r["status"] == "success", r.get("error")
    row = r["data"]["codes"][0]
    assert row["code"] == "sh600036"
    assert len(row["records"]) >= 1
    rec = row["records"][0]
    assert rec["report_end"] and rec["year"] > 0
    assert rec["plan"]  # 分红方案文字存在
    assert r["evidence"][0]["locator"].startswith("dividend list sh600036")


def test_sustainability():
    # 招商银行连续多年分红，应判可持续
    r = _call({"codes": ["sh600036"], "years": 5, "min_pay_years": 3})
    row = r["data"]["codes"][0]
    assert row["pay_years"] >= 3
    assert row["sustainable"] is True


def test_avg_cash_dividend_per_share():
    # 年均每股分红 = 窗口内有效每股分红之和 / years，与 records 自洽
    r = _call({"codes": ["sh600036"], "years": 5})
    row = r["data"]["codes"][0]
    assert row["avg_cash_dividend_per_share"] is not None
    assert row["avg_cash_dividend_per_share"] > 0
    expected = round(
        sum(rec["cash_dividend_per_share"] for rec in row["records"] if rec["cash_dividend_per_share"] is not None) / 5, 4
    )
    assert abs(row["avg_cash_dividend_per_share"] - expected) < 0.01


def test_param_error():
    r = _call({"codes": []})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_years_bounds():
    r = _call({"codes": ["sh600036"], "years": 0})
    assert r["status"] == "error"
    r = _call({"codes": ["sh600036"], "years": 20})
    assert r["status"] == "error"


def test_invalid_code():
    r = _call({"codes": ["zz999999"]})
    assert r["status"] == "success"
    assert any("无返回" in w for w in r["warnings"])


if __name__ == "__main__":
    test_normal()
    test_sustainability()
    test_avg_cash_dividend_per_share()
    test_param_error()
    test_years_bounds()
    test_invalid_code()
    print("dividend-history: 6 项测试全部通过")
