"""Backtest a CTA moving-average trend strategy on the lithium industry index."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from lithium_cta.backtest import run_cta_parameter_sweep, save_backtest_tables
from lithium_cta.config import CTA_PARAM_GRID, DEFAULT_MASTER_DATA_PATH, OUTPUT_DIR


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run CTA moving-average trend strategy.")
    parser.add_argument("--input", default=str(DEFAULT_MASTER_DATA_PATH), help="Master factor dataset CSV path.")
    parser.add_argument("--mode", choices=["long_only", "long_short"], default="long_only", help="CTA position mode.")
    parser.add_argument("--transaction-cost", type=float, default=0.001, help="One-way transaction cost.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.input)
    results = run_cta_parameter_sweep(
        df,
        param_grid=CTA_PARAM_GRID,
        mode=args.mode,
        transaction_cost=args.transaction_cost,
    )

    output_map = {
        "best_nav": OUTPUT_DIR / "cta_trend_strategy_nav.csv",
        "parameter_results": OUTPUT_DIR / "cta_trend_parameter_results.csv",
        "summary": OUTPUT_DIR / "cta_trend_performance_summary.csv",
    }
    save_backtest_tables(results, output_map)

    print("CTA trend strategy backtest completed.")
    print(results["parameter_results"].head())
    print(results["summary"])


if __name__ == "__main__":
    main()

