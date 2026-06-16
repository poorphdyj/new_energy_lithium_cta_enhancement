"""Backtest utilities for multi-factor, CTA, and fused strategies."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from lithium_cta.config import ANNUAL_TRADING_DAYS
from lithium_cta.metrics import calc_max_drawdown, calc_performance


def compute_factor_score(df: pd.DataFrame, factor_weights: dict[str, float]) -> pd.DataFrame:
    """Add an ICIR-weighted factor score to the input dataset."""
    missing = [factor for factor in factor_weights if factor not in df.columns]
    if missing:
        raise ValueError(f"Missing factor columns: {missing}")

    result = df.copy()
    result["date"] = pd.to_datetime(result["date"])
    result = result.dropna(subset=["ret", *factor_weights.keys()]).copy()
    result["score"] = 0.0
    for factor, weight in factor_weights.items():
        result["score"] += result[factor] * weight
    return result.sort_values(["date", "ts_code"]).reset_index(drop=True)


def build_industry_index(df: pd.DataFrame) -> pd.DataFrame:
    """Build an equal-weight industry return and NAV series."""
    industry = (
        df.groupby("date")["ret"]
        .mean()
        .rename("industry_return")
        .reset_index()
        .dropna()
        .sort_values("date")
        .reset_index(drop=True)
    )
    industry["industry_nav"] = (1.0 + industry["industry_return"]).cumprod()
    return industry


def _assign_selection_weights(
    selected: pd.DataFrame,
    method: str,
    output_col: str,
) -> pd.DataFrame:
    """Assign equal or score-proportional weights to selected names."""
    selected = selected.copy()
    if method == "equal":
        selected[output_col] = 1.0 / len(selected)
        return selected

    if method == "score":
        min_score = selected["score"].min()
        selected["score_adj"] = selected["score"] - min_score + 1e-6
        score_sum = selected["score_adj"].sum()
        selected[output_col] = (
            selected["score_adj"] / score_sum
            if score_sum != 0 and pd.notna(score_sum)
            else 1.0 / len(selected)
        )
        return selected

    raise ValueError("weight_method must be either `equal` or `score`.")


def build_base_positions(
    scored_df: pd.DataFrame,
    rebalance_interval: int = 20,
    top_n: int = 5,
    weight_method: str = "equal",
) -> tuple[pd.DataFrame, list[pd.Timestamp]]:
    """Build daily multi-factor positions with one-day signal execution lag."""
    df = scored_df.sort_values(["date", "ts_code"]).copy()
    all_dates = sorted(pd.to_datetime(df["date"].unique()))
    date_to_idx = {date: idx for idx, date in enumerate(all_dates)}
    signal_dates = all_dates[::rebalance_interval]
    records = []

    for i, signal_date in enumerate(signal_dates):
        signal_idx = date_to_idx[signal_date]
        start_idx = signal_idx + 1
        if start_idx >= len(all_dates):
            continue

        if i < len(signal_dates) - 1:
            next_signal_idx = date_to_idx[signal_dates[i + 1]]
            end_idx = min(next_signal_idx + 1, len(all_dates))
        else:
            end_idx = len(all_dates)

        holding_dates = all_dates[start_idx:end_idx]
        current = df[df["date"] == signal_date].copy()
        if len(current) < top_n:
            continue

        selected = current.sort_values("score", ascending=False).head(top_n)
        selected = _assign_selection_weights(selected, method=weight_method, output_col="base_weight")

        for holding_date in holding_dates:
            temp = selected[["ts_code", "name", "score", "base_weight"]].copy()
            temp["date"] = holding_date
            temp["signal_date"] = signal_date
            records.append(temp)

    if not records:
        raise ValueError("No positions were generated. Check input data, top_n, and rebalance settings.")

    positions = pd.concat(records, ignore_index=True)
    return positions, all_dates


def _build_weight_matrix(
    positions: pd.DataFrame,
    value_col: str,
    all_dates: list[pd.Timestamp],
    all_codes: list[str],
) -> pd.DataFrame:
    """Convert daily position records into a date-by-stock weight matrix."""
    return (
        positions.pivot_table(index="date", columns="ts_code", values=value_col, aggfunc="sum")
        .reindex(index=all_dates, columns=all_codes)
        .fillna(0.0)
    )


def _build_return_matrix(
    df: pd.DataFrame,
    all_dates: list[pd.Timestamp],
    all_codes: list[str],
) -> pd.DataFrame:
    """Convert stock daily returns into a date-by-stock return matrix."""
    return df.pivot_table(index="date", columns="ts_code", values="ret", aggfunc="first").reindex(
        index=all_dates,
        columns=all_codes,
    )


def _turnover_cost(weight_matrix: pd.DataFrame, transaction_cost: float) -> pd.Series:
    """Estimate daily one-way transaction costs from target-weight changes."""
    turnover = weight_matrix.diff().abs().sum(axis=1)
    turnover.iloc[0] = weight_matrix.iloc[0].abs().sum()
    return turnover * transaction_cost


def run_multifactor_backtest(
    df: pd.DataFrame,
    factor_weights: dict[str, float],
    rebalance_interval: int = 20,
    top_n: int = 5,
    weight_method: str = "equal",
    transaction_cost: float = 0.0015,
    annual_days: int = ANNUAL_TRADING_DAYS,
) -> dict[str, pd.DataFrame]:
    """Backtest the ICIR-weighted multi-factor stock-selection strategy."""
    scored = compute_factor_score(df, factor_weights)
    positions, all_dates = build_base_positions(
        scored,
        rebalance_interval=rebalance_interval,
        top_n=top_n,
        weight_method=weight_method,
    )
    all_codes = sorted(scored["ts_code"].unique())
    weights = _build_weight_matrix(positions, "base_weight", all_dates, all_codes)
    raw_returns = _build_return_matrix(scored, all_dates, all_codes)
    returns = raw_returns.fillna(0.0)

    strategy_before_cost = (weights * returns).sum(axis=1)
    cost = _turnover_cost(weights, transaction_cost)
    strategy_return = strategy_before_cost - cost
    benchmark_return = raw_returns.mean(axis=1).fillna(0.0)

    nav = pd.DataFrame(
        {
            "date": all_dates,
            "strategy_return_before_cost": strategy_before_cost.values,
            "cost": cost.values,
            "strategy_return": strategy_return.values,
            "benchmark_return": benchmark_return.values,
        }
    )
    nav["strategy_nav"] = (1.0 + nav["strategy_return"]).cumprod()
    nav["benchmark_nav"] = (1.0 + nav["benchmark_return"]).cumprod()
    nav["excess_return"] = nav["strategy_return"] - nav["benchmark_return"]
    nav["excess_nav"] = (1.0 + nav["excess_return"]).cumprod()
    nav["relative_nav"] = nav["strategy_nav"] / nav["benchmark_nav"]
    _, nav["strategy_drawdown"] = calc_max_drawdown(nav["strategy_nav"])
    _, nav["benchmark_drawdown"] = calc_max_drawdown(nav["benchmark_nav"])
    _, nav["excess_drawdown"] = calc_max_drawdown(nav["excess_nav"])

    summary = pd.DataFrame(
        [
            {"portfolio": "ICIR-weighted multi-factor strategy", **calc_performance(nav["strategy_return"], nav["strategy_nav"], annual_days)},
            {"portfolio": "Equal-weight lithium universe benchmark", **calc_performance(nav["benchmark_return"], nav["benchmark_nav"], annual_days)},
            {"portfolio": "Excess return", **calc_performance(nav["excess_return"], nav["excess_nav"], annual_days)},
        ]
    )

    return {"nav": nav, "positions": positions, "summary": summary}


def run_ma_cta_backtest(
    industry_daily: pd.DataFrame,
    short_window: int,
    long_window: int,
    mode: str = "long_only",
    transaction_cost: float = 0.001,
) -> pd.DataFrame:
    """Backtest a moving-average CTA strategy on the industry index."""
    if short_window >= long_window:
        raise ValueError("short_window must be smaller than long_window.")

    result = industry_daily.sort_values("date").copy()
    result["ma_short"] = result["industry_nav"].rolling(short_window).mean()
    result["ma_long"] = result["industry_nav"].rolling(long_window).mean()

    if mode == "long_only":
        result["signal"] = np.where(result["ma_short"] > result["ma_long"], 1.0, 0.0)
    elif mode == "long_short":
        result["signal"] = np.where(result["ma_short"] > result["ma_long"], 1.0, -1.0)
    else:
        raise ValueError("mode must be either `long_only` or `long_short`.")

    result["position"] = result["signal"].shift(1).fillna(0.0)
    result["turnover"] = result["position"].diff().abs().fillna(result["position"].abs())
    result["strategy_return_before_cost"] = result["position"] * result["industry_return"]
    result["cost"] = result["turnover"] * transaction_cost
    result["strategy_return"] = result["strategy_return_before_cost"] - result["cost"]
    result["strategy_nav"] = (1.0 + result["strategy_return"]).cumprod()
    result["benchmark_nav"] = result["industry_nav"]
    result["relative_nav"] = result["strategy_nav"] / result["benchmark_nav"]
    _, result["strategy_drawdown"] = calc_max_drawdown(result["strategy_nav"])
    _, result["benchmark_drawdown"] = calc_max_drawdown(result["benchmark_nav"])
    return result


def run_cta_parameter_sweep(
    df: pd.DataFrame,
    param_grid: list[tuple[int, int]],
    mode: str = "long_only",
    transaction_cost: float = 0.001,
    annual_days: int = ANNUAL_TRADING_DAYS,
) -> dict[str, pd.DataFrame]:
    """Run a CTA parameter sweep and return the best Sharpe result."""
    industry_daily = build_industry_index(df)
    rows = []
    backtests = {}

    for short_window, long_window in param_grid:
        if short_window >= long_window:
            continue

        bt = run_ma_cta_backtest(
            industry_daily,
            short_window=short_window,
            long_window=long_window,
            mode=mode,
            transaction_cost=transaction_cost,
        )
        valid = bt.dropna(subset=["ma_short", "ma_long"]).copy()
        if valid.empty:
            continue

        valid["strategy_nav"] = valid["strategy_nav"] / valid["strategy_nav"].iloc[0]
        valid["benchmark_nav"] = valid["benchmark_nav"] / valid["benchmark_nav"].iloc[0]
        valid["relative_nav"] = valid["strategy_nav"] / valid["benchmark_nav"]
        _, valid["strategy_drawdown"] = calc_max_drawdown(valid["strategy_nav"])
        _, valid["benchmark_drawdown"] = calc_max_drawdown(valid["benchmark_nav"])

        perf = calc_performance(valid["strategy_return"], valid["strategy_nav"], annual_days)
        bench_perf = calc_performance(valid["industry_return"], valid["benchmark_nav"], annual_days)
        relative_return = valid["strategy_nav"].iloc[-1] / valid["benchmark_nav"].iloc[-1] - 1.0
        rows.append(
            {
                "short_window": short_window,
                "long_window": long_window,
                "mode": mode,
                **perf,
                "benchmark_total_return": bench_perf["total_return"],
                "benchmark_annual_return": bench_perf["annual_return"],
                "benchmark_max_drawdown": bench_perf["max_drawdown"],
                "relative_return": relative_return,
            }
        )
        backtests[(short_window, long_window)] = valid

    param_results = pd.DataFrame(rows)
    if param_results.empty:
        raise ValueError("No CTA parameter result was generated.")
    param_results = param_results.sort_values("sharpe", ascending=False).reset_index(drop=True)

    best = param_results.iloc[0]
    best_key = (int(best["short_window"]), int(best["long_window"]))
    best_bt = backtests[best_key].copy()
    holding_days = best_bt[best_bt["position"] != 0]
    holding_win_rate = (holding_days["strategy_return"] > 0).mean()

    strategy_perf = calc_performance(best_bt["strategy_return"], best_bt["strategy_nav"], annual_days)
    benchmark_perf = calc_performance(best_bt["industry_return"], best_bt["benchmark_nav"], annual_days)
    strategy_perf["holding_win_rate"] = holding_win_rate
    strategy_perf["holding_days"] = len(holding_days)
    benchmark_perf["holding_win_rate"] = np.nan
    benchmark_perf["holding_days"] = np.nan

    summary = pd.DataFrame(
        [
            {"portfolio": f"CTA trend strategy MA{best_key[0]}/MA{best_key[1]}", **strategy_perf},
            {"portfolio": "Equal-weight lithium industry benchmark", **benchmark_perf},
        ]
    )

    return {"best_nav": best_bt, "parameter_results": param_results, "summary": summary}


def run_fusion_backtest(
    df: pd.DataFrame,
    factor_weights: dict[str, float],
    cta_short_window: int = 10,
    cta_long_window: int = 30,
    rebalance_interval: int = 20,
    top_n: int = 5,
    weight_method: str = "equal",
    transaction_cost: float = 0.0015,
    annual_days: int = ANNUAL_TRADING_DAYS,
) -> dict[str, pd.DataFrame]:
    """Backtest multi-factor stock selection with CTA exposure control."""
    scored = compute_factor_score(df, factor_weights)
    industry_daily = build_industry_index(scored)
    cta = run_ma_cta_backtest(
        industry_daily,
        short_window=cta_short_window,
        long_window=cta_long_window,
        mode="long_only",
        transaction_cost=0.0,
    )[["date", "position"]].rename(columns={"position": "cta_position"})

    base_positions, all_dates = build_base_positions(
        scored,
        rebalance_interval=rebalance_interval,
        top_n=top_n,
        weight_method=weight_method,
    )
    positions = base_positions.merge(cta, on="date", how="left")
    positions["cta_position"] = positions["cta_position"].fillna(0.0)
    positions["target_weight"] = positions["base_weight"] * positions["cta_position"]

    all_codes = sorted(scored["ts_code"].unique())
    fusion_weights = _build_weight_matrix(positions, "target_weight", all_dates, all_codes)
    base_weights = _build_weight_matrix(base_positions, "base_weight", all_dates, all_codes)
    raw_returns = _build_return_matrix(scored, all_dates, all_codes)
    returns = raw_returns.fillna(0.0)

    fusion_before_cost = (fusion_weights * returns).sum(axis=1)
    multifactor_before_cost = (base_weights * returns).sum(axis=1)
    benchmark_return = raw_returns.mean(axis=1).fillna(0.0)

    fusion_cost = _turnover_cost(fusion_weights, transaction_cost)
    multifactor_cost = _turnover_cost(base_weights, transaction_cost)
    fusion_return = fusion_before_cost - fusion_cost
    multifactor_return = multifactor_before_cost - multifactor_cost

    nav = pd.DataFrame(
        {
            "date": all_dates,
            "fusion_return_before_cost": fusion_before_cost.values,
            "fusion_cost": fusion_cost.values,
            "fusion_return": fusion_return.values,
            "multifactor_return_before_cost": multifactor_before_cost.values,
            "multifactor_cost": multifactor_cost.values,
            "multifactor_return": multifactor_return.values,
            "benchmark_return": benchmark_return.values,
        }
    )
    nav["fusion_nav"] = (1.0 + nav["fusion_return"]).cumprod()
    nav["multifactor_nav"] = (1.0 + nav["multifactor_return"]).cumprod()
    nav["benchmark_nav"] = (1.0 + nav["benchmark_return"]).cumprod()
    nav["fusion_relative_to_benchmark"] = nav["fusion_nav"] / nav["benchmark_nav"]
    nav["fusion_relative_to_multifactor"] = nav["fusion_nav"] / nav["multifactor_nav"]
    _, nav["fusion_drawdown"] = calc_max_drawdown(nav["fusion_nav"])
    _, nav["multifactor_drawdown"] = calc_max_drawdown(nav["multifactor_nav"])
    _, nav["benchmark_drawdown"] = calc_max_drawdown(nav["benchmark_nav"])

    summary = pd.DataFrame(
        [
            {"portfolio": "Multi-factor + CTA fusion strategy", **calc_performance(nav["fusion_return"], nav["fusion_nav"], annual_days)},
            {"portfolio": "Pure ICIR multi-factor strategy", **calc_performance(nav["multifactor_return"], nav["multifactor_nav"], annual_days)},
            {"portfolio": "Equal-weight lithium universe benchmark", **calc_performance(nav["benchmark_return"], nav["benchmark_nav"], annual_days)},
        ]
    )

    return {"nav": nav, "positions": positions, "summary": summary}


def save_backtest_tables(results: dict[str, pd.DataFrame], output_map: dict[str, str | Path]) -> None:
    """Save selected result tables to CSV files."""
    for key, output_path in output_map.items():
        if key not in results:
            continue
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        results[key].to_csv(path, index=False, encoding="utf-8-sig")
