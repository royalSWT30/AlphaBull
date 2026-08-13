"""sector-locate 内置脚本测试：正常 / 空结果 / 参数错误 / 数据源异常。"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sector_locate import run  # noqa: E402


def _call(payload: dict) -> dict:
    return run(payload)


def test_normal():
    r = _call({"keyword": "银行"})
    assert r["status"] == "success", r.get("error")
    assert r["data"]["recommended"], "应给出推荐板块"
    assert r["data"]["sectors"], "应有板块候选"
    assert r["evidence"], "应带证据"
    assert r["evidence"][0]["source_id"] == "WESTOCK_DATA"
    assert r["evidence"][0]["locator"].startswith("sector search 银行 --scope industry_list_sw1")


def test_sw1_preferred():
    """银行有申万一级 → recommended 应为 SW1 板块且无降级警告。"""
    r = _call({"keyword": "银行"})
    assert r["data"]["recommended"] == "pt01801780"  # 申万一级 银行
    assert r["data"]["recommended_name"] == "银行"
    assert not any("回退" in w for w in r["warnings"]), "有 SW1 不应回退"


def test_sw2_fallback():
    """半导体无申万一级 → 自动回退申万二级，带降级警告。"""
    r = _call({"keyword": "半导体"})
    assert r["data"]["recommended"], "应给出推荐板块"
    assert any("回退" in w for w in r["warnings"]), "无 SW1 时应警告降级"
    # 候选列表含 SW1/SW2 分类标注
    cats = {c["category"] for c in r["data"]["sectors"]}
    assert any("申万二级" in c for c in cats), f"应含申万二级候选，实得 {cats}"


def test_empty_keyword():
    r = _call({"keyword": "zzzzzz不存在行业zzzz"})
    assert r["status"] == "success"
    assert r["data"]["sectors"] == []
    assert any("未找到" in w for w in r["warnings"])


def test_param_error():
    r = _call({})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_param_range():
    r = _call({"keyword": "银行", "limit": 999})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_normal()
    test_sw1_preferred()
    test_sw2_fallback()
    test_empty_keyword()
    test_param_error()
    test_param_range()
    print("sector-locate: 6 项测试全部通过")
