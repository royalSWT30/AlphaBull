"""sector-info 2.1 脚本测试（原 test_sector.py 拆分，constituents 部分见本 skill tests/test_sector_constituents.py）。"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sector_info import run  # noqa: E402


def test_sector_info_normal():
    r = run({"sector_code": "pt01801780"})
    assert r["status"] == "success", r.get("error")
    d = r["data"]
    assert d["code"] == "pt01801780"
    assert d["total_market_cap"] is not None, "应有总市值"
    assert d["pe_ratio"] is not None, "应有 PE"
    assert d["data_path"] == "sector_quote_fallback"
    assert any("降级" in w for w in r["warnings"])


def test_sector_info_bad_code():
    r = run({"sector_code": "abc"})
    assert r["status"] == "error"


if __name__ == "__main__":
    test_sector_info_normal()
    test_sector_info_bad_code()
    print("sector-info: 2 项测试全部通过")
