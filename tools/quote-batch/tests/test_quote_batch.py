"""quote-batch 测试：正常 / 空结果 / 参数错误 / 批次边界。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.quote_batch import QuoteBatchTool  # noqa: E402


def _call(payload) -> dict:
    return json.loads(QuoteBatchTool().call(payload))


def test_normal():
    r = _call({"codes": ["sh601398", "sh601939"]})
    assert r["status"] == "success", r.get("error")
    assert len(r["data"]["quotes"]) == 2
    q = r["data"]["quotes"][0]
    assert q["code"] and q["name"]
    assert r["evidence"][0]["locator"].startswith("quote sh601398,sh601939")


def test_batch_split():
    codes = [f"sh60139{i}" for i in range(1, 8)] + ["sz399986"]
    r = _call({"codes": codes, "batch_size": 3})
    assert r["status"] == "success"
    assert len(r["data"]["quotes"]) >= 1  # 部分代码可能无效，但至少指数有效


def test_param_error():
    r = _call({"codes": []})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_empty_codes():
    r = _call({"codes": ["zz999999"]})
    assert r["status"] == "success"
    assert r["data"]["quotes"] == []
    assert any("无返回" in w or "失败" in w for w in r["warnings"])


if __name__ == "__main__":
    test_normal()
    test_batch_split()
    test_param_error()
    test_empty_codes()
    print("quote-batch: 4 项测试全部通过")
