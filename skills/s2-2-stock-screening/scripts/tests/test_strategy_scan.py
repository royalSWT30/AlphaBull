"""strategy-scan 测试：正常 / 无命中 / 参数错误 / limit 边界。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from strategy_scan import run  # noqa: E402


def _call(payload) -> dict:
    return run(payload)


def test_normal():
    r = _call({"strategy": "high_dividend", "limit": 5})
    assert r["status"] == "success", r.get("error")
    assert 0 < len(r["data"]["candidates"]) <= 5
    c = r["data"]["candidates"][0]
    assert c["code"] and c["name"]
    assert r["evidence"][0]["source_id"] == "WESTOCK_TOOL"
    assert "high_dividend" in r["evidence"][0]["locator"]


def test_pb_roe_strategy():
    r = _call({"strategy": "pb_roe", "limit": 5})
    assert r["status"] == "success"
    assert r["data"]["strategy"] == "pb_roe"
    assert len(r["data"]["candidates"]) >= 1


def test_invalid_strategy():
    r = _call({"strategy": "no_such_strategy_xyz", "limit": 5})
    assert r["status"] == "success"  # 数据源不报错则返回空 + warning
    assert r["data"]["candidates"] == []
    assert any("无命中" in w for w in r["warnings"]) or r["warnings"]


def test_param_error():
    r = _call({"strategy": ""})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_limit_bounds():
    r = _call({"strategy": "high_dividend", "limit": 0})
    assert r["status"] == "error"
    r = _call({"strategy": "high_dividend", "limit": 200})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_normal()
    test_pb_roe_strategy()
    test_invalid_strategy()
    test_param_error()
    test_limit_bounds()
    print("strategy-scan: 5 项测试全部通过")
