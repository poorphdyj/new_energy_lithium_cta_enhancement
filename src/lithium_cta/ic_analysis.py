"""Rank IC and ICIR analysis for cross-sectional equity factors."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


FACTOR_NAME_MAP = {
    "mom_20_z": "20D momentum",
    "mom_60_z": "60D momentum",
    "volume_ratio_z": "Volume ratio",
    "relative_strength_z": "1D relative strength",
    "relative_strength_20_z": "20D relative strength",
    "EP_z": "Earnings yield",
    "BP_z": "Book-to-price",
    "revenue_growth_z": "Revenue growth",
    "netprofit_growth_z": "Net profit growth",
    "gross_margin_z": "Gross margin",
    "roe_z": "ROE",
    "roa_z": "ROA",
    "low_volatility_20_z": "20D low volatility",
    "low_volatility_60_z": "60D low volatility",
}


def calc_daily_rank_ic(
    group: pd.DataFrame,
    factor_col: str,
    return_col: str = "future_return_20",
    min_n: int = 10,
) -> float:
    """Calculate one daily Spearman Rank IC value."""
    data = group[[factor_col, return_col]].dropna()
    if len(data) < min_n:
        return np.nan
    if data[factor_col].nunique() <= 1 or data[return_col].nunique() <= 1:
        return np.nan

    ic, _ = spearmanr(data[factor_col], data[return_col])
    return float(ic)


def add_forward_return(
    df: pd.DataFrame,
    holding_period: int = 20,
    price_col: str = "close",
) -> pd.DataFrame:
    """Add forward holding-period return for factor validation only."""
    result = df.sort_values(["ts_code", "date"]).copy()
    result[f"future_return_{holding_period}"] = (
        result.groupby("ts_code")[price_col].shift(-holding_period) / result[price_col] - 1.0
    )
    return result


def run_rank_ic_analysis(
    df: pd.DataFrame,
    factor_list: list[str],
    holding_period: int = 20,
    min_stock_num: int = 10,
    corr_threshold: float = 0.6,
) -> dict[str, pd.DataFrame]:
    """Run Rank IC, ICIR, factor screening, and correlation filtering."""
    working = df.copy()
    working["date"] = pd.to_datetime(working["date"])
    working = add_forward_return(working, holding_period=holding_period)
    return_col = f"future_return_{holding_period}"
    working = working.dropna(subset=[return_col]).copy()

    ic_dict = {}
    for factor in factor_list:
        if factor not in working.columns:
            continue
        ic_dict[factor] = working.groupby("date").apply(
            lambda g: calc_daily_rank_ic(g, factor, return_col=return_col, min_n=min_stock_num)
        )

    ic_df = pd.DataFrame(ic_dict)
    ic_df.index.name = "date"
    ic_df = ic_df.reset_index()

    summary_rows = []
    for factor in ic_dict:
        ic_series = ic_df[factor].dropna()
        if ic_series.empty:
            continue

        ic_mean = ic_series.mean()
        ic_std = ic_series.std()
        icir = ic_mean / ic_std if ic_std != 0 else np.nan
        t_value = ic_mean / (ic_std / np.sqrt(len(ic_series))) if ic_std != 0 else np.nan

        summary_rows.append(
            {
                "factor": factor,
                "factor_name": FACTOR_NAME_MAP.get(factor, factor),
                "IC_mean": ic_mean,
                "IC_std": ic_std,
                "IC_median": ic_series.median(),
                "ICIR": icir,
                "IC_win_rate": (ic_series > 0).mean(),
                "abs_IC_mean": ic_series.abs().mean(),
                "t_value": t_value,
                "valid_days": len(ic_series),
            }
        )

    summary_columns = [
        "factor",
        "factor_name",
        "IC_mean",
        "IC_std",
        "IC_median",
        "ICIR",
        "IC_win_rate",
        "abs_IC_mean",
        "t_value",
        "valid_days",
        "abs_ICIR",
        "factor_direction",
    ]
    ic_summary = pd.DataFrame(summary_rows)
    if not ic_summary.empty:
        ic_summary["abs_ICIR"] = ic_summary["ICIR"].abs()
        ic_summary["factor_direction"] = np.where(ic_summary["IC_mean"] >= 0, "positive", "negative")
        ic_summary = ic_summary.sort_values("abs_ICIR", ascending=False).reset_index(drop=True)
    else:
        ic_summary = pd.DataFrame(columns=summary_columns)

    selected = ic_summary[
        (ic_summary["valid_days"] >= 50)
        & (ic_summary["IC_mean"].abs() >= 0.02)
        & (ic_summary["ICIR"].abs() >= 0.10)
    ].copy() if not ic_summary.empty else pd.DataFrame()

    available_factors = [factor for factor in factor_list if factor in working.columns]
    factor_corr = working[available_factors].corr(method="spearman") if available_factors else pd.DataFrame()

    final_selected_names: list[str] = []
    for factor in selected.get("factor", []):
        keep = True
        for kept_factor in final_selected_names:
            corr_value = factor_corr.loc[factor, kept_factor]
            if abs(corr_value) > corr_threshold:
                keep = False
                break
        if keep:
            final_selected_names.append(factor)

    final_selected = ic_summary[ic_summary["factor"].isin(final_selected_names)].copy()
    if not final_selected.empty:
        final_selected["raw_weight"] = final_selected["ICIR"]
        denom = final_selected["raw_weight"].abs().sum()
        final_selected["weight"] = final_selected["raw_weight"] / denom if denom != 0 else np.nan
    else:
        final_selected["raw_weight"] = np.nan
        final_selected["weight"] = np.nan

    cum_ic = ic_df.copy()
    for factor in ic_dict:
        cum_ic[f"{factor}_cum"] = cum_ic[factor].fillna(0).cumsum()

    return {
        "daily_rank_ic": ic_df,
        "ic_summary": ic_summary,
        "selected_before_corr": selected,
        "final_selected_factors": final_selected,
        "factor_corr": factor_corr,
        "cum_ic": cum_ic,
    }


def save_ic_results(results: dict[str, pd.DataFrame], output_path: str | Path) -> None:
    """Save IC analysis tables to one Excel workbook."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path) as writer:
        for sheet_name, table in results.items():
            table.to_excel(writer, sheet_name=sheet_name[:31], index=(sheet_name == "factor_corr"))
