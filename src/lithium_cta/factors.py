"""Factor construction utilities for the lithium industry universe."""

from __future__ import annotations

import numpy as np
import pandas as pd

from lithium_cta.config import CANDIDATE_FACTORS, DEFAULT_FINAL_FACTORS


def safe_zscore(x: pd.Series) -> pd.Series:
    """Calculate a z-score and return NaN when the cross-section is constant."""
    std = x.std()
    if std == 0 or pd.isna(std):
        return pd.Series(np.nan, index=x.index)
    return (x - x.mean()) / std


def cross_section_winsorize(
    x: pd.Series,
    lower_q: float = 0.01,
    upper_q: float = 0.99,
) -> pd.Series:
    """Clip a daily cross-section by quantiles."""
    lower = x.quantile(lower_q)
    upper = x.quantile(upper_q)
    return x.clip(lower, upper)


def _weighted_average(values: pd.Series, weights: pd.Series) -> float:
    """Return a finite weighted average or NaN when weights are unusable."""
    mask = values.notna() & weights.notna()
    if not mask.any():
        return np.nan

    valid_weights = weights.loc[mask]
    weight_sum = valid_weights.sum()
    if weight_sum == 0 or pd.isna(weight_sum):
        return np.nan

    return float(np.average(values.loc[mask], weights=valid_weights))


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize common Tushare column names to project names."""
    rename_map = {
        "trade_date": "date",
        "vol": "volume",
        "pct_chg": "pct_change",
        "turnover_rate": "turnover",
        "q_sales_yoy": "revenue_growth",
        "grossprofit_margin": "gross_margin",
        "netprofit_yoy": "netprofit_growth",
    }
    return df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})


def build_factor_dataset(
    raw_df: pd.DataFrame,
    candidate_factors: list[str] | None = None,
    final_factors: list[str] | None = None,
) -> pd.DataFrame:
    """Build the master factor dataset from merged daily stock data."""
    candidate_factors = candidate_factors or CANDIDATE_FACTORS
    final_factors = final_factors or DEFAULT_FINAL_FACTORS

    df = _normalize_columns(raw_df).copy()
    if "date" not in df.columns:
        raise ValueError("Input data must contain `date` or `trade_date`.")

    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["ts_code", "date"]).reset_index(drop=True)

    numeric_cols = [
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "pct_change",
        "turnover",
        "pe_ttm",
        "pb",
        "total_mv",
        "revenue_growth",
        "gross_margin",
        "roe",
        "roa",
        "netprofit_growth",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "pct_change" in df.columns:
        pct_abs = df["pct_change"].abs().dropna()
        if not pct_abs.empty and pct_abs.quantile(0.95) > 1:
            df["pct_change"] = df["pct_change"] / 100.0

    df["ret"] = df.groupby("ts_code")["close"].pct_change()
    df["mom_20"] = df.groupby("ts_code")["close"].transform(lambda x: x / x.shift(20) - 1)
    df["mom_60"] = df.groupby("ts_code")["close"].transform(lambda x: x / x.shift(60) - 1)
    df["volume_ma20"] = df.groupby("ts_code")["volume"].transform(lambda x: x.rolling(20).mean())
    df["volume_ratio"] = df["volume"] / df["volume_ma20"]
    df["volatility_20"] = df.groupby("ts_code")["ret"].transform(lambda x: x.rolling(20).std())
    df["volatility_60"] = df.groupby("ts_code")["ret"].transform(lambda x: x.rolling(60).std())
    df["low_volatility_20"] = -df["volatility_20"]
    df["low_volatility_60"] = -df["volatility_60"]
    df["EP"] = 1.0 / df["pe_ttm"]
    df["BP"] = 1.0 / df["pb"]

    df["mv_weight"] = df.groupby("date")["total_mv"].transform(
        lambda x: x / x.sum() if x.sum() and pd.notna(x.sum()) else np.nan
    )

    industry_return = (
        df.groupby("date")
        .apply(lambda g: (g["ret"] * g["mv_weight"]).sum())
        .rename("industry_return")
        .reset_index()
    )
    df = df.merge(industry_return, on="date", how="left")
    df["relative_strength"] = df["ret"] - df["industry_return"]

    industry_mom_20 = (
        df.groupby("date")
        .apply(lambda g: _weighted_average(g["mom_20"], g["total_mv"]))
        .rename("industry_mom_20")
        .reset_index()
    )
    df = df.merge(industry_mom_20, on="date", how="left")
    df["relative_strength_20"] = df["mom_20"] - df["industry_mom_20"]

    df.replace([np.inf, -np.inf], np.nan, inplace=True)
    df = df.dropna(subset=[factor for factor in final_factors if factor in df.columns]).copy()

    for factor in candidate_factors:
        if factor in df.columns:
            df[factor] = df.groupby("date")[factor].transform(cross_section_winsorize)

    for factor in candidate_factors:
        if factor in df.columns:
            df[f"{factor}_z"] = df.groupby("date")[factor].transform(safe_zscore)

    final_z_factors = [f"{factor}_z" for factor in final_factors if f"{factor}_z" in df.columns]
    if final_z_factors:
        df = df.dropna(subset=final_z_factors).copy()

    keep_cols = [
        "date",
        "ts_code",
        "name",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "pct_change",
        "ret",
        "turnover",
        "pe_ttm",
        "pb",
        "total_mv",
        "ann_date",
        "end_date",
        "revenue_growth",
        "netprofit_growth",
        "gross_margin",
        "roe",
        "roa",
        "mv_weight",
        "industry_return",
        "industry_mom_20",
    ]
    keep_cols += candidate_factors
    keep_cols += [f"{factor}_z" for factor in candidate_factors]
    keep_cols = list(dict.fromkeys([col for col in keep_cols if col in df.columns]))

    return df[keep_cols].sort_values(["date", "ts_code"]).reset_index(drop=True)

