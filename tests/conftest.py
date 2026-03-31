"""
StockPulse Shared Test Fixtures
Provides reusable mock data, temporary databases, and common setup.
"""

import os
import sys
import pytest
import tempfile
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import MagicMock

# Ensure the project root is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ---------------------------------------------------------------------------
# Mock stock price DataFrame
# ---------------------------------------------------------------------------

def _make_stock_df(
    days=252,
    start_price=100.0,
    volatility=0.02,
    trend=0.0003,
    seed=42,
):
    """
    Generate a realistic OHLCV DataFrame that mimics yfinance output.

    Args:
        days: Number of trading days.
        start_price: Starting close price.
        volatility: Daily return standard deviation.
        trend: Daily drift (positive = uptrend).
        seed: Random seed for reproducibility.

    Returns:
        pd.DataFrame with columns: Open, High, Low, Close, Volume
        and a DatetimeIndex.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=datetime.now(), periods=days)

    returns = rng.normal(trend, volatility, days)
    closes = start_price * np.cumprod(1 + returns)

    # Build OHLCV
    opens = closes * (1 + rng.uniform(-0.005, 0.005, days))
    highs = np.maximum(opens, closes) * (1 + rng.uniform(0, 0.015, days))
    lows = np.minimum(opens, closes) * (1 - rng.uniform(0, 0.015, days))
    volumes = rng.integers(500_000, 10_000_000, days).astype(float)

    df = pd.DataFrame(
        {"Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": volumes},
        index=dates,
    )
    df.index.name = "Date"
    return df


@pytest.fixture
def mock_stock_df():
    """Standard 252-day uptrend stock DataFrame."""
    return _make_stock_df()


@pytest.fixture
def mock_stock_df_short():
    """Short DataFrame (20 days) to test insufficient-data handling."""
    return _make_stock_df(days=20)


@pytest.fixture
def mock_stock_df_downtrend():
    """252-day downtrend stock DataFrame."""
    return _make_stock_df(trend=-0.0005, seed=99)


# ---------------------------------------------------------------------------
# Mock yfinance info dict (company fundamentals)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_info_undervalued():
    """Mock yfinance info dict for an undervalued, profitable company."""
    return {
        "shortName": "TestCorp Inc.",
        "trailingPE": 12.5,
        "forwardPE": 10.0,
        "priceToBook": 0.8,
        "pegRatio": 0.7,
        "profitMargins": 0.22,
        "returnOnEquity": 0.25,
        "revenueGrowth": 0.25,
        "earningsGrowth": 0.30,
        "debtToEquity": 35.0,
        "currentRatio": 2.5,
        "dividendYield": 0.035,
        "marketCap": 50_000_000_000,
    }


@pytest.fixture
def mock_info_overvalued():
    """Mock yfinance info dict for an overvalued, struggling company."""
    return {
        "shortName": "BubbleTech Ltd.",
        "trailingPE": 85.0,
        "forwardPE": 90.0,
        "priceToBook": 12.0,
        "pegRatio": 3.5,
        "profitMargins": -0.05,
        "returnOnEquity": -0.02,
        "revenueGrowth": -0.10,
        "earningsGrowth": -0.20,
        "debtToEquity": 250.0,
        "currentRatio": 0.6,
        "dividendYield": None,
        "marketCap": 800_000_000,
    }


@pytest.fixture
def mock_info_minimal():
    """Mock info dict with only a few fields populated."""
    return {
        "shortName": "MysteryCo",
        "trailingPE": 18.0,
        "marketCap": 5_000_000_000,
    }


# ---------------------------------------------------------------------------
# Temporary SQLite database for portfolio tests
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_portfolio_db(monkeypatch, tmp_path):
    """
    Provide a temporary SQLite database for portfolio_db tests.
    Monkeypatches DB_PATH so no real database is touched.
    """
    db_file = str(tmp_path / "test_portfolio.db")
    import analysis.portfolio_db as pdb
    monkeypatch.setattr(pdb, "DB_PATH", db_file)
    return db_file


# ---------------------------------------------------------------------------
# Mock options chain DataFrames
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_calls_chain():
    """Mock options calls chain DataFrame."""
    return pd.DataFrame({
        "strike": [90.0, 95.0, 100.0, 105.0, 110.0],
        "volume": [500, 1200, 3000, 800, 200],
        "openInterest": [1000, 2000, 5000, 1500, 600],
        "impliedVolatility": [0.45, 0.38, 0.32, 0.35, 0.40],
        "lastPrice": [12.0, 7.5, 3.2, 1.1, 0.3],
        "bid": [11.8, 7.3, 3.0, 1.0, 0.2],
        "ask": [12.2, 7.7, 3.4, 1.2, 0.4],
    })


@pytest.fixture
def mock_puts_chain():
    """Mock options puts chain DataFrame."""
    return pd.DataFrame({
        "strike": [90.0, 95.0, 100.0, 105.0, 110.0],
        "volume": [200, 600, 2500, 1500, 900],
        "openInterest": [800, 1800, 4500, 3000, 1200],
        "impliedVolatility": [0.40, 0.35, 0.33, 0.38, 0.42],
        "lastPrice": [0.2, 0.8, 2.8, 7.0, 11.5],
        "bid": [0.1, 0.7, 2.6, 6.8, 11.3],
        "ask": [0.3, 0.9, 3.0, 7.2, 11.7],
    })
