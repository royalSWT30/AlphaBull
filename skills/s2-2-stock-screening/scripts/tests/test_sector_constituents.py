"""sector-constituents 内置脚本测试（原 test_sector.py 拆分，sector-info 部分见 s2-1）。"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sector_constituents import run  # noqa: E402


def test_constituents_normal():
    r = run({"sector_code": "pt01801780", "limit": 100})
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    assert d["count"] >= 10, "银行板块成分股应 ≥10"
    codes = [c["code"] for c in d["constituents"]]
    assert len(codes) == len(set(codes)), "应已去重"
    assert r["evidence"][0]["locator"].startswith("sector constituent")


def test_constituents_param_error():
    r = run({})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_constituents_normal()
    test_constituents_param_error()
    print("sector-constituents: 2 项测试全部通过")
