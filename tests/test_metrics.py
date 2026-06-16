import numpy as np
import pandas as pd

from lithium_cta.metrics import calc_max_drawdown, calc_performance


def test_calc_max_drawdown():
    nav = pd.Series([1.0, 1.1, 0.99, 1.2])
    max_drawdown, drawdown = calc_max_drawdown(nav)
    assert np.isclose(max_drawdown, -0.10)
    assert len(drawdown) == len(nav)


def test_calc_performance_returns_expected_keys():
    daily_return = pd.Series([0.01, -0.02, 0.03])
    nav = (1.0 + daily_return).cumprod()
    result = calc_performance(daily_return, nav)
    assert result["trading_days"] == 3
    assert "sharpe" in result

