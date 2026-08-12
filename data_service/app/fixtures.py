"""Small synthetic fixtures used only for interface integration.

The values below deliberately carry ``is_demo=1`` and must not be used as
investment evidence. They let downstream developers work before free online
collectors are connected.
"""

COMPANIES = [
    ("300750.SZ", "宁德时代", "深圳证券交易所", "电池", "CNY", "demo_fixture", None, 1),
    ("600519.SH", "贵州茅台", "上海证券交易所", "白酒", "CNY", "demo_fixture", None, 1),
    ("688981.SH", "中芯国际", "上海证券交易所", "半导体", "CNY", "demo_fixture", None, 1),
]


def _price_rows():
    series = {
        "300750.SZ": [
            ("2025-01-02", 260.0, 263.5, 256.2, 261.3, 19_800_000),
            ("2025-01-03", 261.5, 264.0, 257.8, 259.6, 18_600_000),
            ("2025-01-06", 258.8, 262.1, 255.0, 260.4, 20_100_000),
            ("2025-01-07", 261.0, 266.2, 260.1, 264.8, 21_400_000),
            ("2025-01-08", 264.2, 267.0, 261.3, 263.7, 17_900_000),
        ],
        "600519.SH": [
            ("2025-01-02", 1515.0, 1532.0, 1498.0, 1526.0, 2_860_000),
            ("2025-01-03", 1528.0, 1538.0, 1506.0, 1512.0, 2_640_000),
            ("2025-01-06", 1508.0, 1522.0, 1495.0, 1518.0, 2_710_000),
            ("2025-01-07", 1520.0, 1546.0, 1516.0, 1540.0, 2_990_000),
            ("2025-01-08", 1538.0, 1550.0, 1524.0, 1531.0, 2_530_000),
        ],
        "688981.SH": [
            ("2025-01-02", 92.0, 94.5, 90.8, 93.6, 54_300_000),
            ("2025-01-03", 93.8, 95.0, 91.2, 92.1, 49_800_000),
            ("2025-01-06", 91.5, 94.1, 90.6, 93.4, 52_600_000),
            ("2025-01-07", 94.0, 97.2, 93.5, 96.3, 61_100_000),
            ("2025-01-08", 96.0, 98.0, 94.7, 95.5, 57_400_000),
        ],
    }
    return [
        (symbol, date, open_, high, low, close, volume, "demo_fixture", None, 1)
        for symbol, rows in series.items()
        for date, open_, high, low, close, volume in rows
    ]


PRICES = _price_rows()


def _financial_rows():
    values = {
        "300750.SZ": {
            "2022-12-31": (328_600_000_000, 30_700_000_000, 0.201),
            "2023-12-31": (400_900_000_000, 44_100_000_000, 0.223),
            "2024-12-31": (362_000_000_000, 50_700_000_000, 0.238),
        },
        "600519.SH": {
            "2022-12-31": (127_600_000_000, 62_700_000_000, 0.915),
            "2023-12-31": (150_600_000_000, 74_700_000_000, 0.918),
            "2024-12-31": (174_100_000_000, 86_200_000_000, 0.920),
        },
        "688981.SH": {
            "2022-12-31": (49_500_000_000, 12_100_000_000, 0.381),
            "2023-12-31": (45_300_000_000, 6_400_000_000, 0.194),
            "2024-12-31": (57_800_000_000, 7_000_000_000, 0.180),
        },
    }
    metrics = [
        ("revenue", "营业收入", "CNY"),
        ("net_profit_parent", "归母净利润", "CNY"),
        ("gross_margin", "毛利率", "ratio"),
    ]
    result = []
    for symbol, periods in values.items():
        for period, period_values in periods.items():
            for (metric, metric_name, unit), value in zip(metrics, period_values):
                result.append(
                    (
                        symbol,
                        period,
                        metric,
                        metric_name,
                        value,
                        unit,
                        "demo_fixture",
                        None,
                        f"{int(period[:4]) + 1}-04-01",
                        1,
                    )
                )
    return result


FINANCIALS = _financial_rows()

ANNOUNCEMENTS = [
    ("300750.SZ", "2024年年度报告（演示记录）", "annual_report", "2025-04-01", "demo_fixture", None, 1),
    ("300750.SZ", "关于项目投资进展的公告（演示记录）", "company_update", "2025-05-15", "demo_fixture", None, 1),
    ("600519.SH", "2024年年度报告（演示记录）", "annual_report", "2025-04-01", "demo_fixture", None, 1),
    ("600519.SH", "生产经营情况公告（演示记录）", "company_update", "2025-05-20", "demo_fixture", None, 1),
    ("688981.SH", "2024年年度报告（演示记录）", "annual_report", "2025-04-01", "demo_fixture", None, 1),
    ("688981.SH", "产能建设进展公告（演示记录）", "company_update", "2025-05-28", "demo_fixture", None, 1),
]

EVIDENCE = [
    (
        "300750.SZ",
        "经营概况",
        "这是用于验证证据接口和页码字段的演示文本，不是年报原文。",
        "2024年年度报告（演示文档）",
        None,
        12,
        "2025-04-01",
        "demo_fixture",
        1,
    ),
    (
        "600519.SH",
        "经营概况",
        "这是用于验证证据接口和来源追踪的演示文本，不是年报原文。",
        "2024年年度报告（演示文档）",
        None,
        18,
        "2025-04-01",
        "demo_fixture",
        1,
    ),
    (
        "688981.SH",
        "经营概况",
        "这是用于验证证据检索结果结构的演示文本，不是年报原文。",
        "2024年年度报告（演示文档）",
        None,
        21,
        "2025-04-01",
        "demo_fixture",
        1,
    ),
]

