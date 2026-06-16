"""Backtest the fused multi-factor stock-selection plus CTA exposure strategy."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))

from lithium_cta.backtest import run_fusion_backtest, save_backtest_tables
from lithium_cta.config import DEFAULT_FACTOR_WEIGHTS, DEFAULT_MASTER_DATA_PATH, OUTPUT_DIR


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run multi-factor + CTA fusion backtest.")
    parser.add_argument("--input", default=str(DEFAULT_MASTER_DATA_PATH), help="Master factor dataset CSV path.")
    parser.add_argument("--top-n", type=int, default=5, help="Number of selected stocks.")
    parser.add_argument("--rebalance-interval", type=int, default=20, help="Rebalance interval in trading days.")
    parser.add_argument("--weight-method", choices=["equal", "score"], default="equal", help="Position weighting method.")
    parser.add_argument("--cta-short-window", type=int, default=10, help="Short moving-average window.")
    parser.add_argument("--cta-long-window", type=int, default=30, help="Long moving-average window.")
    parser.add_argument("--transaction-cost", type=float, default=0.0015, help="One-way transaction cost.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = pd.read_csv(args.input)
    results = run_fusion_backtest(
        df,
        factor_weights=DEFAULT_FACTOR_WEIGHTS,
        cta_short_window=args.cta_short_window,
        cta_long_window=args.cta_long_window,
        rebalance_interval=args.rebalance_interval,
        top_n=args.top_n,
        weight_method=args.weight_method,
        transaction_cost=args.transaction_cost,
    )

    output_map = {
        "nav": OUTPUT_DIR / "fusion_multifactor_cta_nav.csv",
        "positions": OUTPUT_DIR / "fusion_multifactor_cta_positions.csv",
        "summary": OUTPUT_DIR / "fusion_multifactor_cta_performance_summary.csv",
    }
    save_backtest_tables(results, output_map)

    print("Fusion multi-factor + CTA backtest completed.")
    print(results["summary"])


if __name__ == "__main__":
    main()

