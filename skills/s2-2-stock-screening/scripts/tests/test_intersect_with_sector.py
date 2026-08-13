"""intersect-with-sector 测试：正常交集 / 多路径去重 / 空交集 / 参数错误。"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from intersect_with_sector import run  # noqa: E402


def _call(payload) -> dict:
    return run(payload)


def test_normal_intersect():
    r = _call({
        "paths": [
            {"path": "A", "items": [{"code": "sh601398", "name": "工商银行"}, {"code": "sh601088", "name": "中国神华"}]},
            {"path": "B", "items": [{"code": "sh601398", "name": "工商银行"}, {"code": "sh600036", "name": "招商银行"}]},
        ],
        "sector_stocks": [
            {"code": "sh601398", "name": "工商银行"}, {"code": "sh600036", "name": "招商银行"},
        ],
    })
    assert r["status"] == "success", r.get("error")
    assert r["data"]["count"] == 2
    codes = {i["code"] for i in r["data"]["intersected"]}
    assert codes == {"sh601398", "sh600036"}
    # 中国神华不在板块内 → excluded
    assert r["data"]["excluded_count"] == 1


def test_multi_path_merge():
    r = _call({
        "paths": [
            {"path": "A", "items": [{"code": "sh601398", "name": "工商银行"}]},
            {"path": "B", "items": [{"code": "sh601398", "name": "工商银行"}]},
            {"path": "C", "items": [{"code": "sh601398", "name": "工商银行"}]},
        ],
        "sector_stocks": [{"code": "sh601398", "name": "工商银行"}],
    })
    assert r["status"] == "success"
    row = r["data"]["intersected"][0]
    assert row["n_paths"] == 3
    assert sorted(row["paths"]) == ["A", "B", "C"]


def test_empty_intersect():
    r = _call({
        "paths": [{"path": "A", "items": [{"code": "sh601088", "name": "中国神华"}]}],
        "sector_stocks": [{"code": "sh601398", "name": "工商银行"}],
    })
    assert r["status"] == "success"
    assert r["data"]["count"] == 0
    assert any("交集为空" in w for w in r["warnings"])


def test_param_error():
    r = _call({"paths": [], "sector_stocks": [{"code": "x"}]})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


def test_min_hits():
    r = _call({
        "paths": [
            {"path": "A", "items": [{"code": "sh601398", "name": "工商银行"}]},
        ],
        "sector_stocks": [{"code": "sh601398", "name": "工商银行"}],
        "min_hits": 2,
    })
    assert r["status"] == "success"
    assert r["data"]["count"] == 0  # 命中 1 条 < 2


if __name__ == "__main__":
    test_normal_intersect()
    test_multi_path_merge()
    test_empty_intersect()
    test_param_error()
    test_min_hits()
    print("intersect-with-sector: 5 项测试全部通过")
