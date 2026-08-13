"""kline-annual / macro-indicator 2.1 脚本测试（原 test_macro.py 迁移）。"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from kline_annual import run as run_kline  # noqa: E402
from macro_indicator import run as run_macro  # noqa: E402


def test_kline_normal():
    r = run_kline({"code": "sz399986", "years": 3})
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    assert len(d["bars"]) >= 2
    assert d["bars"][0]["year"] < d["bars"][-1]["year"], "应按时间正序"
    assert d["growth_approx"].startswith("近")
    assert r["evidence"][0]["locator"].startswith("kline sz399986")


def test_kline_param_error():
    r = run_kline({"code": "sz399986", "years": 1})
    assert r["status"] == "error"


def test_macro_premium():
    r = run_macro({"indicator": "premium_value"})
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    assert d["n_rows"] >= 1
    assert "DividendPremium" in d["columns"], "应含红利溢价字段"
    assert d["latest"]["DividendPremium"] is not None
    assert r["evidence"][0]["locator"] == "macro indicator premium_value"


def test_macro_empty():
    r = run_macro({"indicator": "zzz_not_exist"})
    assert r["status"] == "success"
    assert r["data"]["n_rows"] == 0
    assert any("无返回" in w for w in r["warnings"])


def test_macro_param_error():
    r = run_macro({})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_kline_normal()
    test_kline_param_error()
    test_macro_premium()
    test_macro_empty()
    test_macro_param_error()
    print("kline-annual / macro-indicator: 5 项测试全部通过")
