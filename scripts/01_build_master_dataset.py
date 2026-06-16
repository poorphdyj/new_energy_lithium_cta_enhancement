"""Build the master lithium industry factor dataset from Tushare."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from lithium_cta.config import DEFAULT_MASTER_DATA_PATH
from lithium_cta.data_fetch import build_master_dataset


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the master factor dataset.")
    parser.add_argument("--start-date", default="20230101", help="Tushare start date, such as 20230101.")
    parser.add_argument("--end-date", default="20251231", help="Tushare end date, such as 20251231.")
    parser.add_argument("--output", default=str(DEFAULT_MASTER_DATA_PATH), help="Output CSV path.")
    parser.add_argument("--sleep", type=float, default=0.5, help="Sleep seconds between API calls.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    master_df = build_master_dataset(
        start_date=args.start_date,
        end_date=args.end_date,
        output_path=args.output,
        sleep_seconds=args.sleep,
    )

    print("Master factor dataset created.")
    print(f"Output: {args.output}")
    print(f"Rows: {len(master_df)}")
    print(f"Stocks: {master_df['ts_code'].nunique()}")
    print(f"Date range: {master_df['date'].min().date()} to {master_df['date'].max().date()}")


if __name__ == "__main__":
    main()

