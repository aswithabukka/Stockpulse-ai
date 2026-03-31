"""
StockPulse Test Suite
Tests for analysis modules, caching, and utilities.
"""
import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

import time
import os
import sys
import sqlite3

# Ensure project root is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ============================================================================
# 1. Cache Tests (cache.py)
# ============================================================================

class TestTTLCache:
    """Tests for the TTLCache class."""

    def test_set_and_get(self):
        """Values stored via set() are retrievable via get()."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.set("ticker:AAPL", {"price": 150.0})
        result = cache.get("ticker:AAPL")
        assert result == {"price": 150.0}

    def test_get_missing_key_returns_none(self):
        """get() returns None for a key that was never set."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        assert cache.get("nonexistent") is None

    def test_ttl_expiration(self):
        """A cached value expires after its TTL elapses."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        # Insert with a very short TTL
        cache.set("short_lived", "data", ttl=0.1)
        # Immediately accessible
        assert cache.get("short_lived") == "data"
        # Wait for expiration
        time.sleep(0.15)
        assert cache.get("short_lived") is None

    def test_custom_ttl_overrides_default(self):
        """A per-key TTL overrides the default TTL."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=0.1)
        cache.set("long_lived", "data", ttl=60)
        time.sleep(0.15)
        # Should still be alive because custom ttl=60s
        assert cache.get("long_lived") == "data"

    def test_delete_removes_key(self):
        """delete() removes a specific key."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.set("key1", "val1")
        cache.delete("key1")
        assert cache.get("key1") is None

    def test_delete_nonexistent_key_no_error(self):
        """delete() on a missing key does not raise."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.delete("nope")  # Should not raise

    def test_clear_resets_everything(self):
        """clear() removes all entries and resets hit/miss counters."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.get("a")  # hit
        cache.get("z")  # miss
        cache.clear()
        assert cache.size == 0
        assert cache.hits == 0
        assert cache.misses == 0

    def test_cleanup_removes_expired_entries(self):
        """cleanup() purges only expired entries."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.set("alive", "yes", ttl=60)
        cache.set("dead1", "no", ttl=0.05)
        cache.set("dead2", "no", ttl=0.05)
        time.sleep(0.1)
        cache.cleanup()
        assert cache.size == 1
        assert cache.get("alive") == "yes"

    def test_cache_stats_hit_rate(self):
        """stats property returns correct hit/miss counts and hit_rate."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.set("x", 42)
        cache.get("x")   # hit
        cache.get("x")   # hit
        cache.get("y")   # miss

        stats = cache.stats
        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert stats["size"] == 1
        assert stats["hit_rate"] == "66.7%"

    def test_stats_zero_total(self):
        """stats hit_rate is 0.0% when no gets have been performed."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        assert cache.stats["hit_rate"] == "0.0%"

    def test_size_property(self):
        """size reflects the number of (possibly expired) entries in store."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        assert cache.size == 0
        cache.set("a", 1)
        cache.set("b", 2)
        assert cache.size == 2

    def test_overwrite_existing_key(self):
        """Setting a key that already exists overwrites it."""
        from cache import TTLCache

        cache = TTLCache(default_ttl=60)
        cache.set("key", "old")
        cache.set("key", "new")
        assert cache.get("key") == "new"


# ============================================================================
# 2. Technical Analysis Tests
# ============================================================================

class TestComputeIndicators:
    """Tests for technical.compute_indicators."""

    def test_adds_expected_columns(self, mock_stock_df):
        """compute_indicators adds SMA, RSI, MACD, ATR, OBV, VWAP, MFI columns."""
        from analysis.technical import compute_indicators

        result = compute_indicators(mock_stock_df)

        expected_cols = ["SMA_20", "SMA_50", "EMA_12", "EMA_26", "RSI", "ATR", "OBV", "VWAP"]
        for col in expected_cols:
            assert col in result.columns, f"Missing expected column: {col}"

    def test_macd_columns_present(self, mock_stock_df):
        """MACD sub-columns are added to the DataFrame."""
        from analysis.technical import compute_indicators

        result = compute_indicators(mock_stock_df)
        macd_cols = ["MACD_12_26_9", "MACDs_12_26_9", "MACDh_12_26_9"]
        for col in macd_cols:
            assert col in result.columns, f"Missing MACD column: {col}"

    def test_returns_same_df_if_too_short(self, mock_stock_df_short):
        """If fewer than 30 rows, the original DataFrame is returned unchanged."""
        from analysis.technical import compute_indicators

        result = compute_indicators(mock_stock_df_short)
        # Should not have added SMA_20 (or any indicator) because len < 30
        assert "SMA_20" not in result.columns

    def test_handles_none_input(self):
        """Passing None returns None without error."""
        from analysis.technical import compute_indicators

        assert compute_indicators(None) is None

    def test_handles_empty_dataframe(self):
        """Passing an empty DataFrame returns it unchanged."""
        from analysis.technical import compute_indicators

        empty = pd.DataFrame()
        result = compute_indicators(empty)
        assert result.empty

    def test_mfi_column_present(self, mock_stock_df):
        """MFI (Money Flow Index) column is computed."""
        from analysis.technical import compute_indicators

        result = compute_indicators(mock_stock_df)
        assert "MFI" in result.columns

    def test_indicator_values_are_numeric(self, mock_stock_df):
        """All indicator columns contain numeric values (or NaN for warmup)."""
        from analysis.technical import compute_indicators

        result = compute_indicators(mock_stock_df)
        for col in ["SMA_20", "RSI", "ATR", "OBV"]:
            assert pd.api.types.is_numeric_dtype(result[col]), f"{col} is not numeric"


class TestGenerateSignals:
    """Tests for technical.generate_signals."""

    def test_returns_correct_structure(self, mock_stock_df):
        """generate_signals returns dict with overall, score, signals, summary."""
        from analysis.technical import compute_indicators, generate_signals

        df = compute_indicators(mock_stock_df)
        result = generate_signals(df)

        assert "overall" in result
        assert "score" in result
        assert "signals" in result
        assert "summary" in result
        assert isinstance(result["signals"], list)
        assert isinstance(result["score"], (int, float))

    def test_overall_signal_is_valid(self, mock_stock_df):
        """The overall signal must be one of the five known values."""
        from analysis.technical import compute_indicators, generate_signals

        valid_signals = {"STRONG BUY", "BUY", "HOLD", "SELL", "STRONG SELL"}
        df = compute_indicators(mock_stock_df)
        result = generate_signals(df)
        assert result["overall"] in valid_signals

    def test_individual_signals_have_required_keys(self, mock_stock_df):
        """Each signal dict contains indicator, value, signal, and reason."""
        from analysis.technical import compute_indicators, generate_signals

        df = compute_indicators(mock_stock_df)
        result = generate_signals(df)

        for sig in result["signals"]:
            assert "indicator" in sig
            assert "signal" in sig
            assert "reason" in sig
            # 'value' key must exist (can be None)
            assert "value" in sig

    def test_individual_signal_values_are_valid(self, mock_stock_df):
        """Signal field in each signal entry is one of BUY/SELL/HOLD/STRONG/INFO."""
        from analysis.technical import compute_indicators, generate_signals

        valid = {"STRONG BUY", "BUY", "HOLD", "SELL", "STRONG SELL", "INFO"}
        df = compute_indicators(mock_stock_df)
        result = generate_signals(df)

        for sig in result["signals"]:
            assert sig["signal"] in valid, f"Unexpected signal value: {sig['signal']}"

    def test_insufficient_data_returns_hold(self):
        """With fewer than 50 rows, generate_signals returns HOLD with score 0."""
        from analysis.technical import generate_signals

        short_df = pd.DataFrame(
            {"Close": np.linspace(100, 110, 30)},
            index=pd.bdate_range(end=datetime.now(), periods=30),
        )
        result = generate_signals(short_df)
        assert result["overall"] == "HOLD"
        assert result["score"] == 0
        assert result["summary"] == "Insufficient data"

    def test_none_input_returns_hold(self):
        """Passing None returns HOLD default."""
        from analysis.technical import generate_signals

        result = generate_signals(None)
        assert result["overall"] == "HOLD"
        assert result["score"] == 0

    def test_summary_is_nonempty_string(self, mock_stock_df):
        """The summary field is a non-empty string."""
        from analysis.technical import compute_indicators, generate_signals

        df = compute_indicators(mock_stock_df)
        result = generate_signals(df)
        assert isinstance(result["summary"], str)
        assert len(result["summary"]) > 0


class TestDetectGaps:
    """Tests for technical.detect_gaps."""

    def test_detects_gap_up(self):
        """A gap up above the threshold is detected."""
        from analysis.technical import detect_gaps

        dates = pd.bdate_range(end=datetime.now(), periods=5)
        df = pd.DataFrame({
            "Open":  [100, 100, 100, 105, 100],
            "High":  [102, 102, 102, 107, 102],
            "Low":   [99,  99,  99,  104, 99],
            "Close": [101, 101, 100, 106, 101],
            "Volume": [1e6]*5,
        }, index=dates)

        gaps = detect_gaps(df, threshold=1.5)
        gap_up = [g for g in gaps if g["type"] == "GAP UP"]
        assert len(gap_up) >= 1
        assert gap_up[0]["size_pct"] >= 1.5

    def test_detects_gap_down(self):
        """A gap down below the threshold is detected."""
        from analysis.technical import detect_gaps

        dates = pd.bdate_range(end=datetime.now(), periods=5)
        df = pd.DataFrame({
            "Open":  [100, 100, 100, 95, 100],
            "High":  [102, 102, 102, 97, 102],
            "Low":   [99,  99,  99,  94, 99],
            "Close": [101, 101, 100, 96, 101],
            "Volume": [1e6]*5,
        }, index=dates)

        gaps = detect_gaps(df, threshold=1.5)
        gap_down = [g for g in gaps if g["type"] == "GAP DOWN"]
        assert len(gap_down) >= 1

    def test_no_gaps_on_flat_data(self):
        """A flat price series has no gaps."""
        from analysis.technical import detect_gaps

        dates = pd.bdate_range(end=datetime.now(), periods=60)
        df = pd.DataFrame({
            "Open": [100.0]*60,
            "High": [100.5]*60,
            "Low":  [99.5]*60,
            "Close": [100.0]*60,
            "Volume": [1e6]*60,
        }, index=dates)

        gaps = detect_gaps(df)
        assert gaps == []


# ============================================================================
# 3. Fundamental Analysis Tests
# ============================================================================

class TestAnalyzeFundamentals:
    """Tests for fundamental.analyze_fundamentals."""

    def test_returns_correct_structure(self, mock_info_undervalued):
        """Returns dict with overall, score, metrics, summary."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals(mock_info_undervalued)
        assert "overall" in result
        assert "score" in result
        assert "metrics" in result
        assert "summary" in result
        assert isinstance(result["metrics"], list)

    def test_undervalued_company_gets_buy(self, mock_info_undervalued):
        """An undervalued profitable company receives BUY or STRONG BUY."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals(mock_info_undervalued)
        assert result["overall"] in ("BUY", "STRONG BUY")
        assert result["score"] > 0

    def test_overvalued_company_gets_sell_or_underperform(self, mock_info_overvalued):
        """An overvalued unprofitable company receives SELL or UNDERPERFORM."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals(mock_info_overvalued)
        assert result["overall"] in ("SELL", "UNDERPERFORM")
        assert result["score"] < 0

    def test_pe_below_15_is_undervalued(self):
        """P/E below 15 is rated UNDERVALUED."""
        from analysis.fundamental import analyze_fundamentals

        info = {"trailingPE": 10.0}
        result = analyze_fundamentals(info)
        pe_metrics = [m for m in result["metrics"] if m["name"] == "P/E Ratio"]
        assert len(pe_metrics) == 1
        assert pe_metrics[0]["rating"] == "UNDERVALUED"

    def test_pe_above_40_is_overvalued(self):
        """P/E above 40 is rated OVERVALUED."""
        from analysis.fundamental import analyze_fundamentals

        info = {"trailingPE": 55.0}
        result = analyze_fundamentals(info)
        pe_metrics = [m for m in result["metrics"] if m["name"] == "P/E Ratio"]
        assert len(pe_metrics) == 1
        assert pe_metrics[0]["rating"] == "OVERVALUED"

    def test_negative_pe(self):
        """Negative P/E is rated NEGATIVE."""
        from analysis.fundamental import analyze_fundamentals

        info = {"trailingPE": -5.0}
        result = analyze_fundamentals(info)
        pe_metrics = [m for m in result["metrics"] if m["name"] == "P/E Ratio"]
        assert len(pe_metrics) == 1
        assert pe_metrics[0]["rating"] == "NEGATIVE"

    def test_fair_pe_range(self):
        """P/E between 15 and 25 is rated FAIR."""
        from analysis.fundamental import analyze_fundamentals

        info = {"trailingPE": 20.0}
        result = analyze_fundamentals(info)
        pe_metrics = [m for m in result["metrics"] if m["name"] == "P/E Ratio"]
        assert pe_metrics[0]["rating"] == "FAIR"

    def test_premium_pe_range(self):
        """P/E between 25 and 40 is rated PREMIUM."""
        from analysis.fundamental import analyze_fundamentals

        info = {"trailingPE": 32.0}
        result = analyze_fundamentals(info)
        pe_metrics = [m for m in result["metrics"] if m["name"] == "P/E Ratio"]
        assert pe_metrics[0]["rating"] == "PREMIUM"

    def test_empty_info_returns_na(self):
        """Passing an empty dict returns N/A with score 0."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals({})
        assert result["overall"] == "N/A"
        assert result["score"] == 0

    def test_none_info_returns_na(self):
        """Passing None returns N/A with score 0."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals(None)
        assert result["overall"] == "N/A"
        assert result["score"] == 0

    def test_minimal_info_no_crash(self, mock_info_minimal):
        """A sparse info dict does not crash; missing fields are skipped."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals(mock_info_minimal)
        assert result["overall"] in ("STRONG BUY", "BUY", "HOLD", "SELL", "UNDERPERFORM")

    def test_market_cap_mega(self):
        """Market cap > 200B is classified as Mega Cap."""
        from analysis.fundamental import analyze_fundamentals

        info = {"marketCap": 300_000_000_000}
        result = analyze_fundamentals(info)
        cap_metrics = [m for m in result["metrics"] if m["name"] == "Market Cap"]
        assert len(cap_metrics) == 1
        assert cap_metrics[0]["rating"] == "Mega Cap"

    def test_market_cap_micro(self):
        """Market cap < 300M is classified as Micro Cap."""
        from analysis.fundamental import analyze_fundamentals

        info = {"marketCap": 100_000_000}
        result = analyze_fundamentals(info)
        cap_metrics = [m for m in result["metrics"] if m["name"] == "Market Cap"]
        assert cap_metrics[0]["rating"] == "Micro Cap"

    def test_forward_pe_lower_than_trailing_adds_positive(self):
        """If forward P/E is significantly lower than trailing, a POSITIVE metric is added."""
        from analysis.fundamental import analyze_fundamentals

        info = {"trailingPE": 20.0, "forwardPE": 14.0}
        result = analyze_fundamentals(info)
        forward_metrics = [m for m in result["metrics"] if m["name"] == "Forward P/E vs Trailing"]
        assert len(forward_metrics) == 1
        assert forward_metrics[0]["rating"] == "POSITIVE"

    def test_high_profit_margin_excellent(self):
        """Profit margin above 20% is rated EXCELLENT."""
        from analysis.fundamental import analyze_fundamentals

        info = {"profitMargins": 0.25}
        result = analyze_fundamentals(info)
        pm = [m for m in result["metrics"] if m["name"] == "Profit Margin"]
        assert pm[0]["rating"] == "EXCELLENT"

    def test_negative_profit_margin(self):
        """Negative profit margin is rated NEGATIVE."""
        from analysis.fundamental import analyze_fundamentals

        info = {"profitMargins": -0.10}
        result = analyze_fundamentals(info)
        pm = [m for m in result["metrics"] if m["name"] == "Profit Margin"]
        assert pm[0]["rating"] == "NEGATIVE"

    def test_high_debt_to_equity(self):
        """Debt/Equity above 1.5 is rated HIGH RISK."""
        from analysis.fundamental import analyze_fundamentals

        info = {"debtToEquity": 200.0}  # /100 = 2.0
        result = analyze_fundamentals(info)
        de = [m for m in result["metrics"] if m["name"] == "Debt/Equity"]
        assert de[0]["rating"] == "HIGH RISK"

    def test_strong_current_ratio(self):
        """Current ratio above 2 is rated STRONG."""
        from analysis.fundamental import analyze_fundamentals

        info = {"currentRatio": 3.0}
        result = analyze_fundamentals(info)
        cr = [m for m in result["metrics"] if m["name"] == "Current Ratio"]
        assert cr[0]["rating"] == "STRONG"

    def test_summary_contains_strengths_or_concerns(self, mock_info_undervalued):
        """Summary text mentions strengths or concerns."""
        from analysis.fundamental import analyze_fundamentals

        result = analyze_fundamentals(mock_info_undervalued)
        summary = result["summary"]
        assert "Strengths" in summary or "Concerns" in summary or "completed" in summary


# ============================================================================
# 4. Security Tests (sanitize_ticker)
# ============================================================================

class TestSanitizeTicker:
    """Tests for security.sanitize_ticker."""

    def test_valid_simple_ticker(self):
        """A plain alphabetic ticker is uppercased and returned."""
        from security import sanitize_ticker

        assert sanitize_ticker("aapl") == "AAPL"

    def test_valid_ticker_with_dot(self):
        """Tickers like BRK.B (with a dot) are allowed."""
        from security import sanitize_ticker

        assert sanitize_ticker("brk.b") == "BRK.B"

    def test_valid_ticker_with_dash(self):
        """Tickers with dashes are allowed."""
        from security import sanitize_ticker

        assert sanitize_ticker("brkm-a") == "BRKM-A"

    def test_strips_whitespace(self):
        """Leading/trailing whitespace is removed."""
        from security import sanitize_ticker

        assert sanitize_ticker("  MSFT  ") == "MSFT"

    def test_removes_special_chars(self):
        """SQL injection characters and other specials are stripped."""
        from security import sanitize_ticker

        assert sanitize_ticker("AAPL'; DROP TABLE--") == "AAPLDROPTA"

    def test_removes_script_injection(self):
        """HTML/JS injection attempts are sanitized."""
        from security import sanitize_ticker

        result = sanitize_ticker("<script>alert('x')</script>")
        assert "<" not in result
        assert ">" not in result
        assert "'" not in result

    def test_max_length_10(self):
        """Output is truncated to 10 characters."""
        from security import sanitize_ticker

        assert len(sanitize_ticker("ABCDEFGHIJKLMNO")) == 10

    def test_empty_string(self):
        """Empty string input returns empty string."""
        from security import sanitize_ticker

        assert sanitize_ticker("") == ""

    def test_none_input(self):
        """None input returns empty string."""
        from security import sanitize_ticker

        assert sanitize_ticker(None) == ""

    def test_numeric_ticker(self):
        """Purely numeric tickers (e.g., Hong Kong stocks) are allowed."""
        from security import sanitize_ticker

        assert sanitize_ticker("0700") == "0700"

    def test_mixed_case_uppercased(self):
        """Mixed-case input is uppercased."""
        from security import sanitize_ticker

        assert sanitize_ticker("gOoGl") == "GOOGL"

    def test_only_special_chars_returns_empty(self):
        """Input of only special characters yields empty string."""
        from security import sanitize_ticker

        assert sanitize_ticker("!@#$%^&*()") == ""


# ============================================================================
# 5. Portfolio DB Tests
# ============================================================================

class TestPortfolioDB:
    """Tests for analysis.portfolio_db using a temporary database."""

    def test_add_holding_success(self, tmp_portfolio_db):
        """Adding a valid holding succeeds."""
        from analysis.portfolio_db import add_holding

        result = add_holding("AAPL", 10, 150.0)
        assert result["success"] is True
        assert "Added" in result["message"]

    def test_add_holding_invalid_shares_zero(self, tmp_portfolio_db):
        """Shares <= 0 is rejected."""
        from analysis.portfolio_db import add_holding

        result = add_holding("AAPL", 0, 150.0)
        assert result["success"] is False
        assert "Invalid" in result["error"]

    def test_add_holding_negative_shares(self, tmp_portfolio_db):
        """Negative shares are rejected."""
        from analysis.portfolio_db import add_holding

        result = add_holding("AAPL", -5, 150.0)
        assert result["success"] is False

    def test_add_holding_zero_cost_basis(self, tmp_portfolio_db):
        """Cost basis <= 0 is rejected."""
        from analysis.portfolio_db import add_holding

        result = add_holding("AAPL", 10, 0)
        assert result["success"] is False

    def test_add_holding_empty_ticker(self, tmp_portfolio_db):
        """Empty ticker is rejected."""
        from analysis.portfolio_db import add_holding

        result = add_holding("", 10, 150.0)
        assert result["success"] is False

    def test_add_holding_uppercases_ticker(self, tmp_portfolio_db):
        """Ticker is stored in uppercase."""
        from analysis.portfolio_db import add_holding

        result = add_holding("aapl", 10, 150.0)
        assert "AAPL" in result["message"]

    def test_add_holding_with_custom_date(self, tmp_portfolio_db):
        """Custom purchase date is accepted."""
        from analysis.portfolio_db import add_holding

        result = add_holding("TSLA", 5, 200.0, purchase_date="2025-01-15")
        assert result["success"] is True

    def test_remove_holding_success(self, tmp_portfolio_db):
        """Removing an existing holding succeeds."""
        from analysis.portfolio_db import add_holding, remove_holding, _get_db

        add_holding("AAPL", 10, 150.0)
        # Get the ID of the newly inserted row
        conn = _get_db()
        row = conn.execute("SELECT id FROM holdings ORDER BY id DESC LIMIT 1").fetchone()
        conn.close()
        holding_id = row["id"]

        result = remove_holding(holding_id)
        assert result["success"] is True

    def test_remove_nonexistent_holding(self, tmp_portfolio_db):
        """Removing a non-existent ID returns failure."""
        from analysis.portfolio_db import remove_holding

        result = remove_holding(99999)
        assert result["success"] is False
        assert "not found" in result["error"]

    def test_update_holding_shares(self, tmp_portfolio_db):
        """Updating shares on an existing holding succeeds."""
        from analysis.portfolio_db import add_holding, update_holding, _get_db

        add_holding("MSFT", 20, 300.0)
        conn = _get_db()
        row = conn.execute("SELECT id FROM holdings ORDER BY id DESC LIMIT 1").fetchone()
        conn.close()

        result = update_holding(row["id"], shares=25)
        assert result["success"] is True

    def test_update_holding_nothing_to_update(self, tmp_portfolio_db):
        """update_holding with no changes returns error."""
        from analysis.portfolio_db import add_holding, update_holding, _get_db

        add_holding("MSFT", 20, 300.0)
        conn = _get_db()
        row = conn.execute("SELECT id FROM holdings ORDER BY id DESC LIMIT 1").fetchone()
        conn.close()

        result = update_holding(row["id"])
        assert result["success"] is False
        assert "Nothing to update" in result["error"]

    def test_multiple_holdings_persist(self, tmp_portfolio_db):
        """Multiple holdings are stored and retrievable."""
        from analysis.portfolio_db import add_holding, _get_db

        add_holding("AAPL", 10, 150.0)
        add_holding("GOOGL", 5, 2800.0)
        add_holding("TSLA", 15, 200.0)

        conn = _get_db()
        count = conn.execute("SELECT COUNT(*) as cnt FROM holdings").fetchone()["cnt"]
        conn.close()
        assert count == 3

    def test_database_tables_created(self, tmp_portfolio_db):
        """_get_db creates both holdings and alerts tables."""
        from analysis.portfolio_db import _get_db

        conn = _get_db()
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = {t["name"] for t in tables}
        conn.close()
        assert "holdings" in table_names
        assert "alerts" in table_names

    def test_add_alert(self, tmp_portfolio_db):
        """Adding a price alert works."""
        from analysis.portfolio_db import add_alert, get_alerts

        result = add_alert("AAPL", "price_above", 200.0, "above", "Target hit!")
        assert result["success"] is True

        alerts = get_alerts()
        assert len(alerts) == 1
        assert alerts[0]["ticker"] == "AAPL"
        assert alerts[0]["target_value"] == 200.0

    def test_delete_alert(self, tmp_portfolio_db):
        """Deleting an alert removes it from the database."""
        from analysis.portfolio_db import add_alert, delete_alert, get_alerts

        add_alert("MSFT", "price_below", 300.0, "below")
        alerts = get_alerts()
        alert_id = alerts[0]["id"]

        delete_alert(alert_id)
        assert len(get_alerts()) == 0


# ============================================================================
# 6. Options Tests
# ============================================================================

class TestCalculateMaxPain:
    """Tests for options._calculate_max_pain."""

    def test_returns_valid_strike(self, mock_calls_chain, mock_puts_chain):
        """Max pain returns a strike price from the chain."""
        from analysis.options import _calculate_max_pain

        result = _calculate_max_pain(mock_calls_chain, mock_puts_chain)
        assert result is not None
        all_strikes = set(mock_calls_chain["strike"].tolist() + mock_puts_chain["strike"].tolist())
        assert result in all_strikes

    def test_max_pain_is_numeric(self, mock_calls_chain, mock_puts_chain):
        """Max pain result is a float."""
        from analysis.options import _calculate_max_pain

        result = _calculate_max_pain(mock_calls_chain, mock_puts_chain)
        assert isinstance(result, float)

    def test_empty_chains_return_none(self):
        """Empty call/put chains return None."""
        from analysis.options import _calculate_max_pain

        empty = pd.DataFrame(columns=["strike", "openInterest"])
        result = _calculate_max_pain(empty, empty)
        assert result is None

    def test_single_strike_returns_that_strike(self):
        """With only one strike on each side, max pain is that strike."""
        from analysis.options import _calculate_max_pain

        calls = pd.DataFrame({"strike": [100.0], "openInterest": [1000]})
        puts = pd.DataFrame({"strike": [100.0], "openInterest": [1000]})
        result = _calculate_max_pain(calls, puts)
        assert result == 100.0

    def test_max_pain_reasonable_location(self, mock_calls_chain, mock_puts_chain):
        """Max pain tends to be in the middle of the strike range."""
        from analysis.options import _calculate_max_pain

        result = _calculate_max_pain(mock_calls_chain, mock_puts_chain)
        # Should be within the strike range
        assert 90.0 <= result <= 110.0


class TestGetAtmIV:
    """Tests for options._get_atm_iv."""

    def test_returns_float_for_valid_chain(self, mock_calls_chain):
        """ATM IV is a positive float for a valid chain."""
        from analysis.options import _get_atm_iv

        iv = _get_atm_iv(mock_calls_chain, current_price=100.0)
        assert iv is not None
        assert isinstance(iv, float)
        assert iv > 0

    def test_selects_near_money_options(self, mock_calls_chain):
        """IV is derived from options closest to the current price."""
        from analysis.options import _get_atm_iv

        # At-the-money is 100; the 3 nearest strikes are 95, 100, 105
        iv = _get_atm_iv(mock_calls_chain, current_price=100.0)
        # Expected: average IV of strikes 95(0.38), 100(0.32), 105(0.35)
        expected = (0.38 + 0.32 + 0.35) / 3
        assert abs(iv - expected) < 0.01

    def test_empty_chain_returns_none(self):
        """An empty chain returns None."""
        from analysis.options import _get_atm_iv

        empty = pd.DataFrame(columns=["strike", "impliedVolatility"])
        assert _get_atm_iv(empty, 100.0) is None

    def test_chain_without_iv_column_returns_none(self):
        """A chain missing the impliedVolatility column returns None."""
        from analysis.options import _get_atm_iv

        chain = pd.DataFrame({"strike": [100.0], "volume": [500]})
        assert _get_atm_iv(chain, 100.0) is None


# ============================================================================
# 7. Briefing Tests
# ============================================================================

class TestGetEconomicCalendar:
    """Tests for briefing.get_economic_calendar."""

    def test_returns_list(self):
        """get_economic_calendar returns a list."""
        from analysis.briefing import get_economic_calendar

        result = get_economic_calendar()
        assert isinstance(result, list)

    def test_entries_have_expected_keys(self):
        """Each entry has date, event, impact, days_until, urgency."""
        from analysis.briefing import get_economic_calendar

        result = get_economic_calendar()
        if result:  # may be empty if all dates are in the past
            entry = result[0]
            assert "date" in entry
            assert "event" in entry
            assert "impact" in entry
            assert "days_until" in entry
            assert "urgency" in entry

    def test_only_future_events(self):
        """All returned events are on or after today."""
        from analysis.briefing import get_economic_calendar

        today = datetime.now().date()
        result = get_economic_calendar()
        for entry in result:
            event_date = datetime.strptime(entry["date"], "%Y-%m-%d").date()
            assert event_date >= today

    def test_max_fifteen_results(self):
        """At most 15 events are returned (the function caps at 15)."""
        from analysis.briefing import get_economic_calendar

        result = get_economic_calendar()
        assert len(result) <= 15

    def test_urgency_values(self):
        """Urgency is one of TODAY, TOMORROW, THIS WEEK, or UPCOMING."""
        from analysis.briefing import get_economic_calendar

        valid_urgencies = {"TODAY", "TOMORROW", "THIS WEEK", "UPCOMING"}
        result = get_economic_calendar()
        for entry in result:
            assert entry["urgency"] in valid_urgencies


class TestGetMarketStatus:
    """Tests for briefing._get_market_status."""

    def test_returns_string(self):
        """_get_market_status returns a non-empty string."""
        from analysis.briefing import _get_market_status

        result = _get_market_status()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_returns_valid_status(self):
        """Status is one of the known values."""
        from analysis.briefing import _get_market_status

        valid = {"PRE-MARKET", "OPEN", "AFTER-HOURS", "CLOSED (Weekend)"}
        result = _get_market_status()
        assert result in valid

    @patch("analysis.briefing.datetime")
    def test_weekend_returns_closed(self, mock_dt):
        """Saturday returns CLOSED (Weekend)."""
        mock_dt.now.return_value = datetime(2026, 3, 28, 12, 0)  # Saturday
        mock_dt.strptime = datetime.strptime
        from analysis.briefing import _get_market_status

        result = _get_market_status()
        assert result == "CLOSED (Weekend)"

    @patch("analysis.briefing.datetime")
    def test_premarket_hours(self, mock_dt):
        """Before 9:30 on a weekday returns PRE-MARKET."""
        mock_dt.now.return_value = datetime(2026, 3, 30, 8, 0)  # Monday 8:00 AM
        mock_dt.strptime = datetime.strptime
        from analysis.briefing import _get_market_status

        result = _get_market_status()
        assert result == "PRE-MARKET"

    @patch("analysis.briefing.datetime")
    def test_market_open_hours(self, mock_dt):
        """Between 9:30 and 16:00 on a weekday returns OPEN."""
        mock_dt.now.return_value = datetime(2026, 3, 30, 12, 0)  # Monday noon
        mock_dt.strptime = datetime.strptime
        from analysis.briefing import _get_market_status

        result = _get_market_status()
        assert result == "OPEN"

    @patch("analysis.briefing.datetime")
    def test_after_hours(self, mock_dt):
        """After 16:00 on a weekday returns AFTER-HOURS."""
        mock_dt.now.return_value = datetime(2026, 3, 30, 18, 0)  # Monday 6 PM
        mock_dt.strptime = datetime.strptime
        from analysis.briefing import _get_market_status

        result = _get_market_status()
        assert result == "AFTER-HOURS"
