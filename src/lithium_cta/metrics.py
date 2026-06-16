"""Performance metrics used by the research backtests."""

from __future__ import annotations

import numpy as np
import pandas as pd


def calc_max_drawdown(nav_series: pd.Series) -> tuple[float, pd.Series]:
    """Return max drawdown and the full drawdown series."""
    nav = nav_series.dropna().astype(float)
    if nav.empty:
        return np.nan, pd.Series(dtype=float)

    rolling_max = nav.cummax()
    drawdown = nav / rolling_max - 1.0
    return float(drawdown.min()), drawdown


def calc_performance(
    daily_return: pd.Series,
    nav_series: pd.Series,
    annual_days: int = 252,
) -> dict[str, float]:
    """Calculate common daily-strategy performance statistics."""
    returns = daily_return.dropna().astype(float)
    nav = nav_series.dropna().astype(float)

    if returns.empty or nav.empty:
        return {
            "total_return": np.nan,
            "annual_return": np.nan,
            "annual_volatility": np.nan,
            "sharpe": np.nan,
            "max_drawdown": np.nan,
            "win_rate": np.nan,
            "trading_days": 0,
        }

    start_nav = nav.iloc[0]
    end_nav = nav.iloc[-1]
    total_return = end_nav / start_nav - 1.0 if start_nav != 0 else np.nan
    n_days = len(returns)

    annual_return = (
        (1.0 + total_return) ** (annual_days / n_days) - 1.0
        if n_days > 0 and pd.notna(total_return) and total_return > -1.0
        else np.nan
    )
    annual_volatility = returns.std() * np.sqrt(annual_days)
    sharpe = (
        annual_return / annual_volatility
        if annual_volatility and annual_volatility != 0
        else np.nan
    )
    max_drawdown, _ = calc_max_drawdown(nav)
    win_rate = (returns > 0).mean()

    return {
        "total_return": float(total_return),
        "annual_return": float(annual_return),
        "annual_volatility": float(annual_volatility),
        "sharpe": float(sharpe),
        "max_drawdown": float(max_drawdown),
        "win_rate": float(win_rate),
        "trading_days": int(n_days),
    }

