"""ranking-scan 测试：正常 / 字段标准化 / 参数错误 / limit 边界。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ranking_scan import run  # noqa: E402


def _call(payload) -> dict:
    return run(payload)


def test_normal():
    r = _call({"metric": "fin_valuation", "asc": True, "limit": 10})
    assert r["status"] == "success", r.get("error")
    assert 0 < len(r["data"]["candidates"]) <= 10
    c = r["data"]["candidates"][0]
    # 字段标准化验证：必须是 snake_case，且中文列名已映射
    assert c["code"] and c["name"]
    assert "PE_TTM" not in c and "pe_ratio" in c
    assert r["evidence"][0]["source_id"] == "WESTOCK_TOOL"


def test_field_mapping():
    r = _call({"metric": "fin_valuation", "asc": True, "limit": 5})
    for c in r["data"]["candidates"]:
        # 估值字段应为 None 或数值，绝不存在大写源字段
        assert "DIV_TTM" not in c and "PB_LF" not in c and "代码" not in c
        assert c["pe_ratio"] is None or isinstance(c["pe_ratio"], float)
        assert c["dividend_ratio_ttm"] is None or isinstance(c["dividend_ratio_ttm"], float)


def test_default_metric():
    r = _call({"limit": 3})
    assert r["status"] == "success"
    assert r["data"]["metric"] == "fin_valuation"


def test_param_error():
    r = _call({"metric": ""})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_limit_bounds():
    r = _call({"limit": 0})
    assert r["status"] == "error"
    r = _call({"limit": 500})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_normal()
    test_field_mapping()
    test_default_metric()
    test_param_error()
    test_limit_bounds()
    print("ranking-scan: 5 项测试全部通过")
