"""label-scan 测试：正常 / 参数错误 / limit 边界。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from label_scan import run  # noqa: E402


def _call(payload) -> dict:
    return run(payload)


def test_normal():
    r = _call({"labels": "shareholder_central_state", "limit": 5})
    assert r["status"] == "success", r.get("error")
    assert 0 < len(r["data"]["candidates"]) <= 5
    c = r["data"]["candidates"][0]
    assert c["code"] and c["name"]
    assert r["evidence"][0]["source_id"] == "WESTOCK_TOOL"


def test_invalid_label():
    r = _call({"labels": "no_such_label_xyz", "limit": 5})
    assert r["status"] == "success"
    assert r["data"]["candidates"] == []
    assert any("无命中" in w for w in r["warnings"]) or r["warnings"]


def test_param_error():
    r = _call({"labels": ""})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_limit_bounds():
    r = _call({"labels": "shareholder_central_state", "limit": 0})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_normal()
    test_invalid_label()
    test_param_error()
    test_limit_bounds()
    print("label-scan: 4 项测试全部通过")
