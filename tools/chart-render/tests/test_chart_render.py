"""chart-render 工具测试（纯本地，不依赖网络）。"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))   # tools/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))        # chart-render/
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from src.chart_render import ChartRenderTool  # noqa: E402

# 样例候选池行（口径与 e2e 产出的候选池表一致）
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
    {"rank": 4, "code": "600000", "name": "浦发银行", "tier": "standard", "price": 9.17,
     "pe_ttm": 6.07, "pb_ratio": 0.41, "dividend_ratio_ttm": 4.58, "market_cap": 3054.15,
     "amount": 4.29, "dividend_coverage": 3.27, "dividend_years": 5, "roe_ttm_pct": 6.0,
     "central_ssoe": False, "path": "行业池", "score": 76.22},
]

SAMPLE_REJECTED = [
    {"name": "交通银行", "code": "sh601328", "reason": "ROE 7.5% < 7.5%（蓝筹档线）"},
    {"name": "宁波银行", "code": "sz002142", "reason": "有效股息率 3.75% < 4.0%"},
    {"name": "重庆银行", "code": "sh601963", "reason": "当日成交额 0.70 亿 < 1 亿"},
]


def _call(params: dict) -> dict:
    r = ChartRenderTool().call(json.dumps(params))
    return json.loads(r)


def test_render_all():
    with tempfile.TemporaryDirectory() as td:
        r = _call({"rows": SAMPLE_ROWS, "rejected": SAMPLE_REJECTED,
                   "sector_name": "银行", "date": "2026-08-12", "output_dir": td})
        assert r["status"] == "success", r.get("error")
        assert r["data"]["count"] == 3, r["data"]
        files = [c["file"] for c in r["data"]["charts"]]
        assert len(files) == 3
        for f in files:
            assert os.path.exists(f) and os.path.getsize(f) > 2000, f
        assert r["evidence"][0]["source_id"] == "LOCAL_CALC"


def test_render_partial_types():
    with tempfile.TemporaryDirectory() as td:
        r = _call({"rows": SAMPLE_ROWS, "sector_name": "银行",
                   "output_dir": td, "chart_types": ["dividend_bar"]})
        assert r["status"] == "success"
        assert r["data"]["count"] == 1
        assert r["data"]["charts"][0]["title"] == "有效股息率对比"


def test_unknown_type_only_is_error():
    with tempfile.TemporaryDirectory() as td:
        r = _call({"rows": SAMPLE_ROWS, "output_dir": td, "chart_types": ["nope"]})
        # 全部类型未知 → 无任何产出 → status=error（工具语义：请求无效类型不静默成功）
        assert r["status"] == "error"
        assert any("未知图表类型" in w for w in r["warnings"])


def test_no_rejected_falls_back_tier():
    with tempfile.TemporaryDirectory() as td:
        r = _call({"rows": SAMPLE_ROWS, "sector_name": "银行",
                   "output_dir": td, "chart_types": ["pool_stats"]})
        assert r["status"] == "success"
        assert r["data"]["count"] == 1
        assert "档位" in r["data"]["charts"][0]["title"]


def test_param_error():
    r = _call({"rows": []})
    assert r["status"] == "error"
    assert "参数校验失败" in r["error"]


if __name__ == "__main__":
    test_render_all()
    test_render_partial_types()
    test_unknown_type_only_is_error()
    test_no_rejected_falls_back_tier()
    test_param_error()
    print("chart-render: 5 项测试全部通过")
