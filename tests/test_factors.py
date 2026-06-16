import numpy as np
import pandas as pd

from lithium_cta.factors import cross_section_winsorize, safe_zscore


def test_safe_zscore_constant_series_returns_nan():
    result = safe_zscore(pd.Series([1.0, 1.0, 1.0]))
    assert result.isna().all()


def test_safe_zscore_non_constant_series_is_centered():
    result = safe_zscore(pd.Series([1.0, 2.0, 3.0]))
    assert np.isclose(result.mean(), 0.0)


def test_cross_section_winsorize_clips_extreme_values():
    result = cross_section_winsorize(pd.Series([1.0, 2.0, 100.0]), lower_q=0.0, upper_q=0.5)
    assert result.max() == 2.0

