"""Project configuration and default research parameters."""

from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

DEFAULT_MASTER_DATA_PATH = PROCESSED_DATA_DIR / "master_factor_data_2023_2025.csv"
DEFAULT_IC_EXCEL_PATH = OUTPUT_DIR / "factor_ic_analysis_results.xlsx"

STOCK_POOL = {
    "002466.SZ": "Tianqi Lithium",
    "002460.SZ": "Ganfeng Lithium",
    "300750.SZ": "CATL",
    "300014.SZ": "EVE Energy",
    "300450.SZ": "Lead Intelligent",
    "002709.SZ": "Tinci Materials",
    "300037.SZ": "Capchem",
    "603659.SH": "Putailai",
    "688005.SH": "Ronbay Technology",
    "300769.SZ": "Dynanonic",
    "002812.SZ": "Semcorp",
    "300568.SZ": "Senior Technology",
    "600884.SH": "Shanshan",
    "300035.SZ": "Zhongke Electric",
    "002074.SZ": "Gotion High-Tech",
    "688707.SH": "Zhenhua New Material",
    "002756.SZ": "Yongxing Materials",
    "000408.SZ": "Zangge Mining",
    "300073.SZ": "Easpring Technology",
    "002407.SZ": "Do-Fluoride New Materials",
}

CANDIDATE_FACTORS = [
    "mom_20",
    "mom_60",
    "volume_ratio",
    "relative_strength",
    "relative_strength_20",
    "EP",
    "BP",
    "revenue_growth",
    "netprofit_growth",
    "gross_margin",
    "roe",
    "roa",
    "low_volatility_20",
    "low_volatility_60",
]

DEFAULT_FINAL_FACTORS = [
    "mom_60",
    "volume_ratio",
    "relative_strength_20",
    "EP",
    "BP",
    "revenue_growth",
    "gross_margin",
    "low_volatility_20",
]

DEFAULT_IC_FACTOR_LIST = [f"{factor}_z" for factor in CANDIDATE_FACTORS]

DEFAULT_FACTOR_WEIGHTS = {
    "low_volatility_20_z": 0.273335,
    "gross_margin_z": 0.204519,
    "netprofit_growth_z": 0.200576,
    "mom_20_z": -0.119819,
    "mom_60_z": -0.101272,
    "EP_z": 0.100477,
}

CTA_PARAM_GRID = [
    (5, 20),
    (10, 30),
    (10, 50),
    (20, 60),
    (30, 90),
    (60, 120),
]

ANNUAL_TRADING_DAYS = 252

