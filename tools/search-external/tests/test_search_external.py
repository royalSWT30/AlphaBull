"""search-external 测试：检索契约 + 结果封装校验。"""

import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.search_external import SearchExternalTool  # noqa: E402


def test_contract_normal():
    r = json.loads(SearchExternalTool().call({"query": "10年期国债收益率 2026"}))
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    assert d["contract"]["query"] == "10年期国债收益率 2026"
    assert d["contract"]["required_fields"] == ["title", "url", "date"]
    assert d["hits"] == []
    assert any("WebSearch" in w for w in r["warnings"])
    assert r["evidence"] == [], "契约本身不产生事实，evidence 应为空（事实在 build_result 阶段落）"


def test_contract_param_error():
    r = json.loads(SearchExternalTool().call({"query": "x"}))  # min_length=2
    assert r["status"] == "error"


def test_contract_max_results_bound():
    r = json.loads(SearchExternalTool().call({"query": "测试", "max_results": 11}))
    assert r["status"] == "error"


def test_build_result_ok():
    hits = [
        {"title": "中债收益率曲线", "url": "https://yield.chinabond.com.cn/", "date": "2026-08-10", "snippet": "10Y 国债 2.1%"},
    ]
    r = json.loads(SearchExternalTool.build_result("10年期国债收益率", hits))
    assert r["status"] == "success"
    assert len(r["data"]["hits"]) == 1
    assert r["data"]["hits"][0]["url"].startswith("https://")
    assert r["evidence"][0]["source_id"] == "WEB"


def test_build_result_drops_unverifiable():
    hits = [
        {"title": "有来源有日期", "url": "https://a.com/", "date": "2026-08-01"},
        {"title": "缺 URL", "date": "2026-08-01"},
        {"title": "缺日期", "url": "https://b.com/"},
        {"title": "空标题但双字段齐全", "url": "https://c.com/", "date": "2026-08-02"},
    ]
    r = json.loads(SearchExternalTool.build_result("测试检索", hits))
    assert len(r["data"]["hits"]) == 2, "缺 url 或 date 的命中必须被剔除"
    assert any("剔除 2 条" in w for w in r["warnings"])


if __name__ == "__main__":
    test_contract_normal()
    test_contract_param_error()
    test_contract_max_results_bound()
    test_build_result_ok()
    test_build_result_drops_unverifiable()
    print("search-external: 5 项测试全部通过")
