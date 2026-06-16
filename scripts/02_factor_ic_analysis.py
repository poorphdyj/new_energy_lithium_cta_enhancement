"""Run Rank IC and ICIR analysis for candidate factors."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from lithium_cta.config import DEFAULT_IC_EXCEL_PATH, DEFAULT_IC_FACTOR_LIST, DEFAULT_MASTER_DATA_PATH
from lithium_cta.ic_analysis import run_rank_ic_analysis, save_ic_results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run factor IC/ICIR analysis.")
    parser.add_argument("--input", default=str(DEFAULT_MASTER_DATA_PATH), help="Master factor dataset CSV path.")
    parser.add_argument("--output", default=str(DEFAULT_IC_EXCEL_PATH), help="Output Excel workbook path.")
    parser.add_argument("--holding-period", type=int, default=20, help="Forward return horizon in trading days.")
    parser.add_argument("--min-stock-num", type=int, default=10, help="Minimum stocks per day for IC calculation.")
    parser.add_argument("--corr-threshold", type=float, default=0.6, help="Spearman correlation threshold.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.input)
    results = run_rank_ic_analysis(
        df,
        factor_list=DEFAULT_IC_FACTOR_LIST,
        holding_period=args.holding_period,
        min_stock_num=args.min_stock_num,
        corr_threshold=args.corr_threshold,
    )
    save_ic_results(results, args.output)

    print("Factor IC analysis completed.")
    print(f"Output: {args.output}")
    print("Final selected factors:")
    print(results["final_selected_factors"][["factor", "ICIR", "weight"]])


if __name__ == "__main__":
    main()

