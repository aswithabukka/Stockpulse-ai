"""
Risk & Performance Metrics Engine
Calculates Sharpe, Sortino, max drawdown, VaR, relative strength,
and other risk metrics that any serious trader needs before sizing a position.
"""

import numpy as np
import pandas as pd
import yfinance as yf


def calculate_risk_metrics(hist: pd.DataFrame, ticker: str = None) -> dict:
    """Full risk profile for a stock."""
    if hist is None or hist.empty or len(hist) < 30:
        return {"error": "Insufficient data for risk analysis"}

    close = hist["Close"]
    returns = close.pct_change().dropna()

    # --- Core Risk Metrics ---
    annualized_vol = float(returns.std() * np.sqrt(252) * 100)
    avg_daily_return = float(returns.mean())
    annualized_return = float(avg_daily_return * 252 * 100)

    # Sharpe Ratio (risk-free rate ~4.5% given current environment)
    risk_free_rate = 0.045
    excess_return = annualized_return / 100 - risk_free_rate
    sharpe = round(excess_return / (annualized_vol / 100), 2) if annualized_vol > 0 else 0

    # Sortino Ratio (only penalizes downside volatility)
    downside_returns = returns[returns < 0]
    downside_vol = float(downside_returns.std() * np.sqrt(252)) if len(downside_returns) > 0 else 0.001
    sortino = round(excess_return / downside_vol, 2) if downside_vol > 0 else 0

    # --- Drawdown Analysis ---
    cumulative = (1 + returns).cumprod()
    running_max = cumulative.cummax()
    drawdown_series = (cumulative - running_max) / running_max
    max_drawdown = float(drawdown_series.min() * 100)
    current_drawdown = float(drawdown_series.iloc[-1] * 100)

    # Time in drawdown
    in_drawdown = (drawdown_series < -0.01).sum()
    drawdown_pct_time = round(in_drawdown / len(drawdown_series) * 100, 1)

    # Drawdown data for chart (last 6 months)
    dd_chart = drawdown_series.tail(180)
    drawdown_chart = {
        "dates": [d.strftime("%Y-%m-%d") for d in dd_chart.index],
        "values": [round(float(v) * 100, 2) for v in dd_chart.values]
    }

    # Calmar Ratio (return / max drawdown)
    calmar = round(annualized_return / abs(max_drawdown), 2) if max_drawdown != 0 else 0

    # --- Value at Risk (VaR) ---
    var_95 = float(np.percentile(returns, 5) * 100)
    var_99 = float(np.percentile(returns, 1) * 100)
    cvar_95 = float(returns[returns <= np.percentile(returns, 5)].mean() * 100)

    # --- Win Rate ---
    winning_days = (returns > 0).sum()
    total_days = len(returns)
    win_rate = round(winning_days / total_days * 100, 1)

    avg_win = float(returns[returns > 0].mean() * 100) if winning_days > 0 else 0
    avg_loss = float(returns[returns < 0].mean() * 100) if (returns < 0).sum() > 0 else 0
    profit_factor = round(abs(avg_win / avg_loss), 2) if avg_loss != 0 else 0

    # --- Relative Strength vs SPY ---
    rs_data = _calculate_relative_strength(hist, ticker)

    # --- Beta & Alpha (vs SPY) ---
    beta_alpha = _calculate_beta_alpha(returns)

    # --- Volatility Regime ---
    recent_vol = float(returns.tail(20).std() * np.sqrt(252) * 100)
    historical_vol = annualized_vol
    vol_regime = "EXPANDING" if recent_vol > historical_vol * 1.2 else \
                 "CONTRACTING" if recent_vol < historical_vol * 0.8 else "NORMAL"

    # --- Risk Rating ---
    risk_score = _compute_risk_score(annualized_vol, max_drawdown, sharpe, var_95)

    return {
        "annualized_return": round(annualized_return, 2),
        "annualized_volatility": round(annualized_vol, 2),
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "calmar_ratio": calmar,
        "max_drawdown": round(max_drawdown, 2),
        "current_drawdown": round(current_drawdown, 2),
        "drawdown_pct_time": drawdown_pct_time,
        "drawdown_chart": drawdown_chart,
        "var_95": round(var_95, 2),
        "var_99": round(var_99, 2),
        "cvar_95": round(cvar_95, 2),
        "win_rate": win_rate,
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "profit_factor": profit_factor,
        "beta": beta_alpha["beta"],
        "alpha": beta_alpha["alpha"],
        "r_squared": beta_alpha["r_squared"],
        "relative_strength": rs_data,
        "volatility_regime": vol_regime,
        "recent_volatility": round(recent_vol, 2),
        "risk_rating": risk_score,
        "summary": _risk_summary(risk_score, sharpe, max_drawdown, annualized_vol)
    }


def _calculate_relative_strength(hist: pd.DataFrame, ticker: str = None) -> dict:
    """Calculate performance of stock vs SPY over multiple timeframes."""
    try:
        spy = yf.Ticker("SPY")
        spy_hist = spy.history(period="1y")
        if spy_hist.empty:
            return {"available": False}

        stock_close = hist["Close"]
        spy_close = spy_hist["Close"]

        # Align dates
        common_dates = stock_close.index.intersection(spy_close.index)
        if len(common_dates) < 20:
            return {"available": False}

        sc = stock_close.loc[common_dates]
        sp = spy_close.loc[common_dates]

        periods = {"1w": 5, "1m": 21, "3m": 63, "6m": 126, "1y": 252}
        rs = {}

        for label, days in periods.items():
            if len(sc) >= days:
                stock_ret = (float(sc.iloc[-1]) / float(sc.iloc[-days]) - 1) * 100
                spy_ret = (float(sp.iloc[-1]) / float(sp.iloc[-days]) - 1) * 100
                rs[label] = {
                    "stock": round(stock_ret, 2),
                    "spy": round(spy_ret, 2),
                    "spread": round(stock_ret - spy_ret, 2)
                }

        # RS Line for chart (stock / SPY ratio normalized)
        ratio = (sc / sp).tail(180)
        ratio_normalized = (ratio / ratio.iloc[0] * 100)

        rs_chart = {
            "dates": [d.strftime("%Y-%m-%d") for d in ratio_normalized.index],
            "values": [round(float(v), 2) for v in ratio_normalized.values]
        }

        # Is stock outperforming?
        if len(rs) > 0:
            recent_spread = rs.get("1m", rs.get("1w", {})).get("spread", 0)
            status = "OUTPERFORMING" if recent_spread > 2 else \
                     "UNDERPERFORMING" if recent_spread < -2 else "IN LINE"
        else:
            status = "N/A"

        return {
            "available": True,
            "periods": rs,
            "chart": rs_chart,
            "status": status
        }
    except Exception:
        return {"available": False}


def _calculate_beta_alpha(returns: pd.Series) -> dict:
    """Calculate beta and alpha vs SPY."""
    try:
        spy = yf.Ticker("SPY")
        spy_hist = spy.history(period="1y")
        spy_returns = spy_hist["Close"].pct_change().dropna()

        common = returns.index.intersection(spy_returns.index)
        if len(common) < 30:
            return {"beta": None, "alpha": None, "r_squared": None}

        sr = returns.loc[common].values
        mr = spy_returns.loc[common].values

        # Linear regression: stock = alpha + beta * market
        cov = np.cov(sr, mr)
        beta = round(float(cov[0, 1] / cov[1, 1]), 2)
        alpha = round(float((sr.mean() - beta * mr.mean()) * 252 * 100), 2)

        # R-squared
        correlation = np.corrcoef(sr, mr)[0, 1]
        r_squared = round(float(correlation ** 2), 2)

        return {"beta": beta, "alpha": alpha, "r_squared": r_squared}
    except Exception:
        return {"beta": None, "alpha": None, "r_squared": None}


def _compute_risk_score(vol, max_dd, sharpe, var_95) -> dict:
    """Assign a risk rating from 1-10."""
    score = 5  # Start neutral

    # Volatility
    if vol > 50:
        score += 3
    elif vol > 35:
        score += 2
    elif vol > 25:
        score += 1
    elif vol < 15:
        score -= 1

    # Max drawdown
    if max_dd < -40:
        score += 2
    elif max_dd < -25:
        score += 1
    elif max_dd > -10:
        score -= 1

    # Sharpe
    if sharpe < 0:
        score += 1
    elif sharpe > 1:
        score -= 1

    # VaR
    if var_95 < -3:
        score += 1
    elif var_95 > -1.5:
        score -= 1

    score = max(1, min(10, score))

    labels = {
        1: "VERY LOW", 2: "VERY LOW", 3: "LOW", 4: "MODERATE-LOW",
        5: "MODERATE", 6: "MODERATE-HIGH", 7: "HIGH",
        8: "HIGH", 9: "VERY HIGH", 10: "EXTREME"
    }

    return {"score": score, "label": labels[score]}


def _risk_summary(risk_score, sharpe, max_dd, vol) -> str:
    label = risk_score["label"]
    parts = [f"Risk level is {label} ({risk_score['score']}/10)."]

    if sharpe >= 1:
        parts.append(f"Excellent risk-adjusted returns (Sharpe: {sharpe}).")
    elif sharpe >= 0.5:
        parts.append(f"Decent risk-adjusted returns (Sharpe: {sharpe}).")
    elif sharpe >= 0:
        parts.append(f"Weak risk-adjusted returns (Sharpe: {sharpe}).")
    else:
        parts.append(f"Negative risk-adjusted returns (Sharpe: {sharpe}) — losing money after risk.")

    if max_dd < -30:
        parts.append(f"Severe max drawdown of {max_dd:.1f}% — stomach-churning drops.")
    elif max_dd < -15:
        parts.append(f"Notable max drawdown of {max_dd:.1f}%.")

    return " ".join(parts)
