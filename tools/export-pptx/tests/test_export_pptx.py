"""export-pptx 工具测试（纯本地，不依赖网络）。"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))   # tools/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))        # export-pptx/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from src.export_pptx import ExportPptxTool  # noqa: E402

SAMPLE_ROWS = [
    {"rank": 1, "code": "600036", "name": "招商银行", "tier": "standard", "price": 38.7,
     "pe_ttm": 6.47, "pb_ratio": 0.88, "dividend_ratio_ttm": 5.21, "market_cap": 9760.08,
     "amount": 21.59, "dividend_coverage": 3.72, "dividend_years": 5, "roe_ttm_pct": 11.8,
     "central_ssoe": True, "path": "行业池", "score": 87.87},
    {"rank": 2, "code": "601998", "name": "中信银行", "tier": "standard", "price": 7.6,
     "pe_ttm": 5.94, "pb_ratio": 0.58, "dividend_ratio_ttm": 5.01, "market_cap": 4229.03,
     "amount": 3.02, "dividend_coverage": 3.58, "dividend_years": 5, "roe_ttm_pct": 8.4,
     "central_ssoe": True, "path": "行业池", "score": 86.27},
    {"rank": 3, "code": "601398", "name": "工商银行", "tier": "bluechip", "price": 7.52,
     "pe_ttm": 7.22, "pb_ratio": 0.69, "dividend_ratio_ttm": 4.13, "market_cap": 26801.75,
     "amount": 24.03, "dividend_coverage": 2.95, "dividend_years": 5, "roe_ttm_pct": 8.6,
     "central_ssoe": True, "path": "行业池", "score": 78.14},
]

SAMPLE_REJECTED = [
    {"name": "交通银行", "code": "sh601328", "reason": "ROE 7.5% < 7.5%（蓝筹档线）"},
    {"name": "宁波银行", "code": "sz002142", "reason": "有效股息率 3.75% < 4.0%"},
]


def _call(params: dict) -> dict:
    r = ExportPptxTool().call(json.dumps(params))
    return json.loads(r)


def test_full_deck():
    with tempfile.TemporaryDirectory() as td:
        r = _call({"rows": SAMPLE_ROWS, "rejected": SAMPLE_REJECTED,
                   "sector_name": "银行", "date": "2026-08-12", "output_dir": td,
                   "insurance_cost": 1.4, "pool_size": 42, "passed_count": 27})
        assert r["status"] == "success", r.get("error")
        assert os.path.exists(r["data"]["file"])
        assert os.path.getsize(r["data"]["file"]) > 10000
        assert r["data"]["pages"] == 5, r["data"]["pages"]  # 未提供 charts → 无可视化页
        assert r["evidence"][0]["source_id"] == "LOCAL_CALC"


def test_with_charts_warning_when_none():
    with tempfile.TemporaryDirectory() as td:
        r = _call({"rows": SAMPLE_ROWS, "sector_name": "银行",
                   "output_dir": td, "date": "2026-08-12"})
        assert r["status"] == "success"
        assert r["data"]["pages"] == 5
        assert any("未提供" in w for w in r["warnings"])


def test_param_error():
    r = _call({"rows": []})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


if __name__ == "__main__":
    test_full_deck()
    test_with_charts_warning_when_none()
    test_param_error()
    print("export-pptx: 3 项测试全部通过")
