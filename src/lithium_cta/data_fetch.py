"""Tushare data fetching and master dataset assembly."""

from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lithium_cta.config import STOCK_POOL
from lithium_cta.factors import build_factor_dataset


def get_tushare_client(token: str | None = None):
    """Create a Tushare pro client from an explicit token or environment variable."""
    token = token or os.getenv("TUSHARE_TOKEN")
    if not token:
        raise EnvironmentError("Set TUSHARE_TOKEN before fetching data.")

    import tushare as ts

    ts.set_token(token)
    return ts.pro_api()


def fetch_one_stock_data(
    pro,
    ts_code: str,
    name: str,
    start_date: str,
    end_date: str,
) -> pd.DataFrame | None:
    """Fetch and merge daily, valuation, and financial data for one stock."""
    daily = pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
    if daily.empty:
        return None

    daily["trade_date"] = pd.to_datetime(daily["trade_date"])

    daily_basic = pro.daily_basic(
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        fields="ts_code,trade_date,turnover_rate,pe_ttm,pb,total_mv",
    )
    if not daily_basic.empty:
        daily_basic["trade_date"] = pd.to_datetime(daily_basic["trade_date"])

    fina = pro.fina_indicator(
        ts_code=ts_code,
        fields=(
            "ts_code,"
            "ann_date,"
            "end_date,"
            "q_sales_yoy,"
            "grossprofit_margin,"
            "roe,"
            "roa,"
            "netprofit_yoy"
        ),
    )

    market = pd.merge(daily, daily_basic, on=["ts_code", "trade_date"], how="left")

    if not fina.empty:
        fina["ann_date"] = pd.to_datetime(fina["ann_date"])
        fina["end_date"] = pd.to_datetime(fina["end_date"])
        fina = fina.dropna(subset=["ann_date"])
        fina = fina.sort_values(["ts_code", "ann_date", "end_date"])
        fina = fina.drop_duplicates(subset=["ts_code", "ann_date"], keep="last")

        market = pd.merge_asof(
            market.sort_values("trade_date"),
            fina.sort_values("ann_date"),
            by="ts_code",
            left_on="trade_date",
            right_on="ann_date",
            direction="backward",
        )
    else:
        market["ann_date"] = pd.NaT
        market["end_date"] = pd.NaT
        market["q_sales_yoy"] = np.nan
        market["grossprofit_margin"] = np.nan
        market["roe"] = np.nan
        market["roa"] = np.nan
        market["netprofit_yoy"] = np.nan

    market["name"] = name
    market["ts_code"] = ts_code
    return market


def build_master_dataset(
    start_date: str,
    end_date: str,
    stock_pool: dict[str, str] | None = None,
    output_path: str | Path | None = None,
    sleep_seconds: float = 0.5,
) -> pd.DataFrame:
    """Fetch all stocks and save the cleaned master factor dataset."""
    stock_pool = stock_pool or STOCK_POOL
    pro = get_tushare_client()
    frames: list[pd.DataFrame] = []

    for idx, (ts_code, name) in enumerate(stock_pool.items(), start=1):
        print(f"[{idx}/{len(stock_pool)}] Fetching {name} ({ts_code})")
        try:
            one_stock = fetch_one_stock_data(pro, ts_code, name, start_date, end_date)
            if one_stock is not None and not one_stock.empty:
                frames.append(one_stock)
        except Exception as exc:
            print(f"Failed to fetch {ts_code}: {exc}")
        time.sleep(sleep_seconds)

    if not frames:
        raise ValueError("No stock data was fetched. Check Tushare token and API permissions.")

    raw_df = pd.concat(frames, ignore_index=True)
    master_df = build_factor_dataset(raw_df)

    if output_path is not None:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        master_df.to_csv(output_path, index=False, encoding="utf-8-sig")

    return master_df

