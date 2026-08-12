import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import DB_PATH
from app.database import Database
from app.providers.akshare_provider import AkshareProvider
from app.repository import Repository


def parse_args():
    parser = argparse.ArgumentParser(description="获取少量免费真实数据并写入 Demo 数据库")
    parser.add_argument("--symbol", default="300750.SZ")
    parser.add_argument("--price-start", default="2025-01-01")
    parser.add_argument("--price-end", default="2025-01-31")
    parser.add_argument("--years", nargs="+", type=int, default=[2022, 2023, 2024])
    parser.add_argument("--announcement-start", default="2025-01-01")
    parser.add_argument("--announcement-end", default="2025-12-31")
    return parser.parse_args()


def main():
    args = parse_args()
    database = Database(DB_PATH)
    database.initialize(seed_demo=True)
    repository = Repository(database)
    provider = AkshareProvider()

    print(f"Fetching real prices for {args.symbol} ...")
    prices = provider.fetch_prices(args.symbol, args.price_start, args.price_end)
    price_count = repository.replace_demo_prices(args.symbol, prices)

    print(f"Fetching real financials for {args.symbol} ...")
    financials = provider.fetch_financials(args.symbol, args.years)
    financial_count = repository.replace_demo_financials(args.symbol, financials)

    print(f"Fetching real annual-report announcements for {args.symbol} ...")
    announcements = provider.fetch_annual_report_announcements(
        args.symbol, args.announcement_start, args.announcement_end
    )
    announcement_count = repository.replace_demo_announcements(args.symbol, announcements)

    print(
        "Completed: "
        f"prices={price_count}, financials={financial_count}, announcements={announcement_count}"
    )
    print("Open /v1/sources/status to compare real_count and demo_count.")


if __name__ == "__main__":
    main()

