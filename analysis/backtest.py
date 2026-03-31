"""
Backtesting Engine
Tests how recommendation signals would have performed historically.
Simulates trades based on technical signals and composite scores.
"""

import yfinance as yf
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

from analysis.technical import compute_indicators, generate_signals
from analysis.fundamental import analyze_fundamentals


def run_backtest(ticker_symbol, period="2y", initial_capital=10000, strategy="signals"):
    """
    Run a backtest on a ticker using the recommendation engine's signals.

    Args:
        ticker_symbol: Stock ticker
        period: How far back to test (1y, 2y, 5y)
        initial_capital: Starting capital
        strategy: 'signals' (buy/sell on tech signals) or 'composite' (buy/sell on composite score)

    Returns:
        Dict with trades, performance metrics, equity curve
    """
    try:
        stock = yf.Ticker(ticker_symbol)
        hist = stock.history(period=period)

        if hist.empty or len(hist) < 60:
            return {"available": False, "error": "Insufficient historical data"}

        info = stock.info
        company_name = info.get("shortName", ticker_symbol)

        if strategy == "signals":
            result = _backtest_signals(hist, initial_capital)
        else:
            result = _backtest_composite(hist, stock, initial_capital)

        # Buy & hold comparison
        buy_hold_return = (float(hist["Close"].iloc[-1]) / float(hist["Close"].iloc[0]) - 1) * 100
        buy_hold_final = initial_capital * (1 + buy_hold_return / 100)

        # Strategy metrics
        strategy_return = (result["final_value"] / initial_capital - 1) * 100
        outperformance = strategy_return - buy_hold_return

        result.update({
            "available": True,
            "ticker": ticker_symbol,
            "name": company_name,
            "period": period,
            "initial_capital": initial_capital,
            "strategy": strategy,
            "strategy_return": round(strategy_return, 2),
            "buy_hold_return": round(buy_hold_return, 2),
            "buy_hold_final": round(buy_hold_final, 2),
            "outperformance": round(outperformance, 2),
            "start_date": hist.index[0].strftime("%Y-%m-%d"),
            "end_date": hist.index[-1].strftime("%Y-%m-%d"),
            "total_days": len(hist),
        })

        # Summary
        if outperformance > 5:
            result["summary"] = f"Strategy outperformed buy & hold by {outperformance:.1f}% over {period}. {result['total_trades']} trades with {result['win_rate']:.0f}% win rate."
        elif outperformance > -5:
            result["summary"] = f"Strategy performed roughly in line with buy & hold ({outperformance:+.1f}%). {result['total_trades']} trades executed."
        else:
            result["summary"] = f"Strategy underperformed buy & hold by {abs(outperformance):.1f}%. Consider adjusting signal sensitivity."

        return result

    except Exception as e:
        return {"available": False, "error": str(e)}


def _backtest_signals(hist, initial_capital):
    """
    Backtest using rolling technical signals.
    Uses a 50-day window to generate signals, trades on signal changes.
    """
    cash = initial_capital
    shares = 0
    position = None  # None, 'long'
    trades = []
    equity_curve = []
    window = 50

    for i in range(window, len(hist)):
        window_data = hist.iloc[i - window:i + 1].copy()
        current_price = float(hist["Close"].iloc[i])
        current_date = hist.index[i].strftime("%Y-%m-%d")

        # Track equity
        portfolio_value = cash + (shares * current_price if shares > 0 else 0)
        equity_curve.append({
            "date": current_date,
            "value": round(portfolio_value, 2)
        })

        # Generate signal every 5 days (not every day — too noisy)
        if i % 5 != 0:
            continue

        try:
            with_indicators = compute_indicators(window_data)
            signals = generate_signals(with_indicators)
            signal = signals["overall"]
            score = signals["score"]
        except Exception:
            continue

        # Entry: BUY signal when not in position
        if position is None and ("BUY" in signal) and score >= 2:
            shares = int(cash * 0.95 / current_price)  # Keep 5% cash reserve
            if shares > 0:
                cost = shares * current_price
                cash -= cost
                position = "long"
                trades.append({
                    "date": current_date,
                    "action": "BUY",
                    "price": round(current_price, 2),
                    "shares": shares,
                    "cost": round(cost, 2),
                    "signal": signal,
                    "score": score,
                })

        # Exit: SELL signal when in position
        elif position == "long" and ("SELL" in signal) and score <= -1:
            revenue = shares * current_price
            entry_cost = trades[-1]["cost"]
            pnl = revenue - entry_cost
            pnl_pct = (revenue / entry_cost - 1) * 100

            trades.append({
                "date": current_date,
                "action": "SELL",
                "price": round(current_price, 2),
                "shares": shares,
                "revenue": round(revenue, 2),
                "pnl": round(pnl, 2),
                "pnl_pct": round(pnl_pct, 2),
                "signal": signal,
                "score": score,
            })

            cash += revenue
            shares = 0
            position = None

    # Close any open position at end
    final_price = float(hist["Close"].iloc[-1])
    if position == "long" and shares > 0:
        revenue = shares * final_price
        entry_cost = trades[-1]["cost"] if trades else 0
        pnl = revenue - entry_cost
        trades.append({
            "date": hist.index[-1].strftime("%Y-%m-%d"),
            "action": "SELL (Close)",
            "price": round(final_price, 2),
            "shares": shares,
            "revenue": round(revenue, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round((revenue / entry_cost - 1) * 100, 2) if entry_cost > 0 else 0,
            "signal": "END OF PERIOD",
            "score": 0,
        })
        cash += revenue
        shares = 0

    final_value = cash

    # Calculate metrics
    sell_trades = [t for t in trades if "pnl" in t]
    wins = [t for t in sell_trades if t["pnl"] > 0]
    losses = [t for t in sell_trades if t["pnl"] <= 0]
    total_trades = len(sell_trades)
    win_rate = (len(wins) / total_trades * 100) if total_trades > 0 else 0

    avg_win = np.mean([t["pnl_pct"] for t in wins]) if wins else 0
    avg_loss = np.mean([t["pnl_pct"] for t in losses]) if losses else 0
    profit_factor = abs(sum(t["pnl"] for t in wins) / sum(t["pnl"] for t in losses)) if losses and sum(t["pnl"] for t in losses) != 0 else float("inf")

    # Max drawdown from equity curve
    max_dd = 0
    peak = initial_capital
    for point in equity_curve:
        if point["value"] > peak:
            peak = point["value"]
        dd = (point["value"] - peak) / peak * 100
        if dd < max_dd:
            max_dd = dd

    # Thin equity curve for chart (max 200 points)
    step = max(1, len(equity_curve) // 200)
    chart_equity = equity_curve[::step]

    return {
        "final_value": round(final_value, 2),
        "total_trades": total_trades,
        "winning_trades": len(wins),
        "losing_trades": len(losses),
        "win_rate": round(win_rate, 1),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "profit_factor": round(profit_factor, 2) if profit_factor != float("inf") else "N/A",
        "max_drawdown": round(max_dd, 2),
        "trades": trades[-20:],  # Last 20 trades
        "equity_curve": chart_equity,
    }


def _backtest_composite(hist, stock, initial_capital):
    """
    Backtest using a simplified composite score approach.
    Checks momentum + mean reversion signals.
    """
    cash = initial_capital
    shares = 0
    position = None
    trades = []
    equity_curve = []

    # Use simple momentum + RSI strategy as proxy for composite
    hist_copy = hist.copy()
    hist_copy = compute_indicators(hist_copy)

    for i in range(50, len(hist_copy)):
        current_price = float(hist_copy["Close"].iloc[i])
        current_date = hist_copy.index[i].strftime("%Y-%m-%d")

        portfolio_value = cash + (shares * current_price if shares > 0 else 0)
        equity_curve.append({"date": current_date, "value": round(portfolio_value, 2)})

        if i % 5 != 0:
            continue

        row = hist_copy.iloc[i]
        rsi = row.get("RSI", 50)
        sma20 = row.get("SMA_20", current_price)
        sma50 = row.get("SMA_50", current_price)

        if pd.isna(rsi) or pd.isna(sma20) or pd.isna(sma50):
            continue

        # Composite-like scoring
        score = 0
        if current_price > sma20:
            score += 1
        if current_price > sma50:
            score += 1
        if sma20 > sma50:
            score += 1
        if rsi < 35:
            score += 2  # Oversold bounce
        elif rsi > 70:
            score -= 2  # Overbought

        # Volume confirmation
        if "OBV" in hist_copy.columns:
            obv = row.get("OBV", 0)
            obv_prev = hist_copy["OBV"].iloc[i - 5] if i >= 5 else obv
            if not pd.isna(obv) and not pd.isna(obv_prev) and obv > obv_prev:
                score += 1

        # Buy when composite score >= 3
        if position is None and score >= 3:
            shares = int(cash * 0.95 / current_price)
            if shares > 0:
                cost = shares * current_price
                cash -= cost
                position = "long"
                trades.append({
                    "date": current_date,
                    "action": "BUY",
                    "price": round(current_price, 2),
                    "shares": shares,
                    "cost": round(cost, 2),
                    "signal": f"Composite score: {score}",
                    "score": score,
                })

        # Sell when score <= -1 or stop loss
        elif position == "long" and shares > 0:
            entry_price = trades[-1]["price"]
            pnl_pct = (current_price / entry_price - 1) * 100

            if score <= -1 or pnl_pct < -7:  # -7% stop loss
                revenue = shares * current_price
                entry_cost = trades[-1]["cost"]
                pnl = revenue - entry_cost

                reason = "STOP LOSS" if pnl_pct < -7 else f"Score: {score}"
                trades.append({
                    "date": current_date,
                    "action": "SELL",
                    "price": round(current_price, 2),
                    "shares": shares,
                    "revenue": round(revenue, 2),
                    "pnl": round(pnl, 2),
                    "pnl_pct": round(pnl_pct, 2),
                    "signal": reason,
                    "score": score,
                })
                cash += revenue
                shares = 0
                position = None

    # Close open position
    if position == "long" and shares > 0:
        final_price = float(hist_copy["Close"].iloc[-1])
        revenue = shares * final_price
        entry_cost = trades[-1]["cost"] if trades else 0
        pnl = revenue - entry_cost
        trades.append({
            "date": hist_copy.index[-1].strftime("%Y-%m-%d"),
            "action": "SELL (Close)",
            "price": round(final_price, 2),
            "shares": shares,
            "revenue": round(revenue, 2),
            "pnl": round(pnl, 2),
            "pnl_pct": round((revenue / entry_cost - 1) * 100, 2) if entry_cost > 0 else 0,
            "signal": "END OF PERIOD",
            "score": 0,
        })
        cash += revenue

    final_value = cash
    sell_trades = [t for t in trades if "pnl" in t]
    wins = [t for t in sell_trades if t["pnl"] > 0]
    losses = [t for t in sell_trades if t["pnl"] <= 0]
    total_trades = len(sell_trades)
    win_rate = (len(wins) / total_trades * 100) if total_trades > 0 else 0

    avg_win = np.mean([t["pnl_pct"] for t in wins]) if wins else 0
    avg_loss = np.mean([t["pnl_pct"] for t in losses]) if losses else 0
    profit_factor = abs(sum(t["pnl"] for t in wins) / sum(t["pnl"] for t in losses)) if losses and sum(t["pnl"] for t in losses) != 0 else float("inf")

    max_dd = 0
    peak = initial_capital
    for point in equity_curve:
        if point["value"] > peak:
            peak = point["value"]
        dd = (point["value"] - peak) / peak * 100
        if dd < max_dd:
            max_dd = dd

    step = max(1, len(equity_curve) // 200)
    chart_equity = equity_curve[::step]

    return {
        "final_value": round(final_value, 2),
        "total_trades": total_trades,
        "winning_trades": len(wins),
        "losing_trades": len(losses),
        "win_rate": round(win_rate, 1),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "profit_factor": round(profit_factor, 2) if profit_factor != float("inf") else "N/A",
        "max_drawdown": round(max_dd, 2),
        "trades": trades[-20:],
        "equity_curve": chart_equity,
    }
