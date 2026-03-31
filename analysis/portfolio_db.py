"""
Portfolio Tracker with SQLite
Manages holdings, cost basis, P&L, allocation analysis, and correlation.
"""

import os
import sqlite3
import json
import yfinance as yf
import numpy as np
import pandas as pd
from datetime import datetime


DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "portfolio.db")


def _get_db():
    """Get a database connection and ensure tables exist."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS holdings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            shares REAL NOT NULL,
            cost_basis REAL NOT NULL,
            purchase_date TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            target_value REAL NOT NULL,
            condition TEXT NOT NULL,
            message TEXT DEFAULT '',
            active INTEGER DEFAULT 1,
            triggered INTEGER DEFAULT 0,
            triggered_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    return conn


def add_holding(ticker, shares, cost_basis, purchase_date=None, notes=""):
    """Add a stock holding to the portfolio."""
    if not ticker or shares <= 0 or cost_basis <= 0:
        return {"success": False, "error": "Invalid input"}

    purchase_date = purchase_date or datetime.now().strftime("%Y-%m-%d")
    conn = _get_db()
    try:
        conn.execute(
            "INSERT INTO holdings (ticker, shares, cost_basis, purchase_date, notes) VALUES (?, ?, ?, ?, ?)",
            (ticker.upper(), shares, cost_basis, purchase_date, notes)
        )
        conn.commit()
        return {"success": True, "message": f"Added {shares} shares of {ticker.upper()} at ${cost_basis:.2f}"}
    finally:
        conn.close()


def remove_holding(holding_id):
    """Remove a holding by ID."""
    conn = _get_db()
    try:
        cursor = conn.execute("DELETE FROM holdings WHERE id = ?", (holding_id,))
        conn.commit()
        if cursor.rowcount > 0:
            return {"success": True, "message": "Holding removed"}
        return {"success": False, "error": "Holding not found"}
    finally:
        conn.close()


def update_holding(holding_id, shares=None, cost_basis=None, notes=None):
    """Update an existing holding."""
    conn = _get_db()
    try:
        updates = []
        params = []
        if shares is not None:
            updates.append("shares = ?")
            params.append(shares)
        if cost_basis is not None:
            updates.append("cost_basis = ?")
            params.append(cost_basis)
        if notes is not None:
            updates.append("notes = ?")
            params.append(notes)

        if not updates:
            return {"success": False, "error": "Nothing to update"}

        params.append(holding_id)
        conn.execute(f"UPDATE holdings SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()
        return {"success": True, "message": "Holding updated"}
    finally:
        conn.close()


def get_portfolio():
    """Get full portfolio with current prices and P&L."""
    conn = _get_db()
    try:
        rows = conn.execute("SELECT * FROM holdings ORDER BY ticker, purchase_date").fetchall()

        if not rows:
            return {
                "holdings": [],
                "summary": {"total_invested": 0, "total_value": 0, "total_pnl": 0, "total_pnl_pct": 0},
                "allocation": [],
                "by_ticker": {},
            }

        holdings = []
        total_invested = 0
        total_value = 0

        # Group by ticker to minimize API calls
        tickers = list(set(row["ticker"] for row in rows))
        prices = {}
        for t in tickers:
            try:
                hist = yf.Ticker(t).history(period="5d")
                if not hist.empty:
                    prices[t] = float(hist["Close"].iloc[-1])
            except Exception:
                prices[t] = None

        for row in rows:
            ticker = row["ticker"]
            shares = row["shares"]
            cost_basis = row["cost_basis"]
            total_cost = shares * cost_basis
            current_price = prices.get(ticker)
            current_value = shares * current_price if current_price else None
            pnl = current_value - total_cost if current_value else None
            pnl_pct = (pnl / total_cost * 100) if pnl is not None and total_cost > 0 else None

            total_invested += total_cost
            if current_value:
                total_value += current_value

            holdings.append({
                "id": row["id"],
                "ticker": ticker,
                "shares": shares,
                "cost_basis": round(cost_basis, 2),
                "total_cost": round(total_cost, 2),
                "current_price": round(current_price, 2) if current_price else None,
                "current_value": round(current_value, 2) if current_value else None,
                "pnl": round(pnl, 2) if pnl is not None else None,
                "pnl_pct": round(pnl_pct, 2) if pnl_pct is not None else None,
                "purchase_date": row["purchase_date"],
                "notes": row["notes"],
            })

        total_pnl = total_value - total_invested
        total_pnl_pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0

        # Allocation by ticker
        by_ticker = {}
        for h in holdings:
            t = h["ticker"]
            if t not in by_ticker:
                by_ticker[t] = {
                    "ticker": t,
                    "total_shares": 0,
                    "total_cost": 0,
                    "current_value": 0,
                    "avg_cost_basis": 0,
                    "current_price": h["current_price"],
                }
            by_ticker[t]["total_shares"] += h["shares"]
            by_ticker[t]["total_cost"] += h["total_cost"]
            if h["current_value"]:
                by_ticker[t]["current_value"] += h["current_value"]

        allocation = []
        for t, data in by_ticker.items():
            data["avg_cost_basis"] = round(data["total_cost"] / data["total_shares"], 2) if data["total_shares"] > 0 else 0
            pnl = data["current_value"] - data["total_cost"]
            data["pnl"] = round(pnl, 2)
            data["pnl_pct"] = round(pnl / data["total_cost"] * 100, 2) if data["total_cost"] > 0 else 0
            data["allocation_pct"] = round(data["current_value"] / total_value * 100, 1) if total_value > 0 else 0
            data["total_cost"] = round(data["total_cost"], 2)
            data["current_value"] = round(data["current_value"], 2)
            allocation.append(data)

        allocation.sort(key=lambda x: x["current_value"], reverse=True)

        return {
            "holdings": holdings,
            "summary": {
                "total_invested": round(total_invested, 2),
                "total_value": round(total_value, 2),
                "total_pnl": round(total_pnl, 2),
                "total_pnl_pct": round(total_pnl_pct, 2),
                "num_holdings": len(holdings),
                "num_tickers": len(by_ticker),
            },
            "allocation": allocation,
        }
    finally:
        conn.close()


def get_portfolio_correlation():
    """Calculate correlation matrix between portfolio holdings."""
    conn = _get_db()
    try:
        tickers = [row["ticker"] for row in conn.execute("SELECT DISTINCT ticker FROM holdings").fetchall()]
        if len(tickers) < 2:
            return {"available": False, "error": "Need at least 2 holdings for correlation"}

        # Fetch 6 months of price data
        price_data = {}
        for t in tickers:
            try:
                hist = yf.Ticker(t).history(period="6mo")
                if not hist.empty:
                    price_data[t] = hist["Close"].pct_change().dropna()
            except Exception:
                continue

        if len(price_data) < 2:
            return {"available": False, "error": "Insufficient data for correlation"}

        df = pd.DataFrame(price_data)
        corr = df.corr()

        # Format for frontend
        matrix = []
        tickers_with_data = list(corr.columns)
        for t1 in tickers_with_data:
            row = {}
            for t2 in tickers_with_data:
                row[t2] = round(float(corr.loc[t1, t2]), 2)
            matrix.append({"ticker": t1, "correlations": row})

        # Find highly correlated pairs
        high_corr = []
        for i, t1 in enumerate(tickers_with_data):
            for j, t2 in enumerate(tickers_with_data):
                if i < j:
                    val = float(corr.loc[t1, t2])
                    if abs(val) > 0.7:
                        high_corr.append({
                            "pair": f"{t1}/{t2}",
                            "correlation": round(val, 2),
                            "note": "Highly correlated — limited diversification" if val > 0.7 else "Negatively correlated — good hedge"
                        })

        return {
            "available": True,
            "tickers": tickers_with_data,
            "matrix": matrix,
            "high_correlations": high_corr,
            "diversification_score": round(_diversification_score(corr), 1),
        }
    finally:
        conn.close()


def _diversification_score(corr_matrix):
    """Score from 0-100 indicating how well diversified the portfolio is."""
    n = len(corr_matrix)
    if n < 2:
        return 0
    avg_corr = (corr_matrix.sum().sum() - n) / (n * n - n)
    return max(0, min(100, (1 - avg_corr) * 100))


# ==================== ALERTS ====================

def add_alert(ticker, alert_type, target_value, condition, message=""):
    """
    Add a price/volume alert.

    alert_type: 'price_above', 'price_below', 'volume_spike', 'pct_change'
    condition: 'above', 'below'
    """
    conn = _get_db()
    try:
        conn.execute(
            "INSERT INTO alerts (ticker, alert_type, target_value, condition, message) VALUES (?, ?, ?, ?, ?)",
            (ticker.upper(), alert_type, target_value, condition, message)
        )
        conn.commit()
        return {"success": True, "message": f"Alert set for {ticker.upper()}: {alert_type} {condition} {target_value}"}
    finally:
        conn.close()


def get_alerts(active_only=True):
    """Get all alerts."""
    conn = _get_db()
    try:
        query = "SELECT * FROM alerts"
        if active_only:
            query += " WHERE active = 1"
        query += " ORDER BY created_at DESC"
        rows = conn.execute(query).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def delete_alert(alert_id):
    """Delete an alert."""
    conn = _get_db()
    try:
        conn.execute("DELETE FROM alerts WHERE id = ?", (alert_id,))
        conn.commit()
        return {"success": True}
    finally:
        conn.close()


def check_alerts():
    """Check all active alerts against current prices. Returns triggered alerts."""
    conn = _get_db()
    triggered = []
    try:
        alerts = conn.execute("SELECT * FROM alerts WHERE active = 1 AND triggered = 0").fetchall()
        if not alerts:
            return []

        # Group by ticker
        by_ticker = {}
        for alert in alerts:
            t = alert["ticker"]
            if t not in by_ticker:
                by_ticker[t] = []
            by_ticker[t].append(dict(alert))

        for ticker, ticker_alerts in by_ticker.items():
            try:
                hist = yf.Ticker(ticker).history(period="5d")
                if hist.empty:
                    continue

                current_price = float(hist["Close"].iloc[-1])
                prev_price = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else current_price
                pct_change = (current_price / prev_price - 1) * 100
                current_vol = float(hist["Volume"].iloc[-1])
                avg_vol = float(hist["Volume"].mean())

                for alert in ticker_alerts:
                    alert_type = alert["alert_type"]
                    target = alert["target_value"]
                    condition = alert["condition"]
                    is_triggered = False

                    if alert_type == "price_above" and current_price >= target:
                        is_triggered = True
                    elif alert_type == "price_below" and current_price <= target:
                        is_triggered = True
                    elif alert_type == "pct_change" and abs(pct_change) >= target:
                        is_triggered = True
                    elif alert_type == "volume_spike" and avg_vol > 0 and (current_vol / avg_vol) >= target:
                        is_triggered = True

                    if is_triggered:
                        conn.execute(
                            "UPDATE alerts SET triggered = 1, triggered_at = ? WHERE id = ?",
                            (datetime.now().isoformat(), alert["id"])
                        )
                        triggered.append({
                            **alert,
                            "current_price": round(current_price, 2),
                            "pct_change": round(pct_change, 2),
                            "triggered_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        })
            except Exception:
                continue

        conn.commit()
        return triggered
    finally:
        conn.close()


def reset_alert(alert_id):
    """Reset a triggered alert so it can fire again."""
    conn = _get_db()
    try:
        conn.execute("UPDATE alerts SET triggered = 0, triggered_at = NULL WHERE id = ?", (alert_id,))
        conn.commit()
        return {"success": True}
    finally:
        conn.close()
