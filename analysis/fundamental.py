"""
Fundamental Analysis Engine
Evaluates P/E, P/B, revenue growth, margins, debt ratios, and dividend yield.
"""

import numpy as np


def analyze_fundamentals(info: dict) -> dict:
    """Analyze a stock's fundamental metrics and produce a rating."""
    if not info:
        return {"overall": "N/A", "score": 0, "metrics": [], "summary": "No fundamental data available"}

    metrics = []
    score = 0

    # --- Valuation ---
    pe = info.get("trailingPE") or info.get("forwardPE")
    if pe is not None:
        if pe < 0:
            metrics.append({"name": "P/E Ratio", "value": round(pe, 2), "rating": "NEGATIVE", "note": "Negative earnings — company is unprofitable"})
            score -= 1
        elif pe < 15:
            metrics.append({"name": "P/E Ratio", "value": round(pe, 2), "rating": "UNDERVALUED", "note": "P/E below 15 — potentially undervalued"})
            score += 2
        elif pe < 25:
            metrics.append({"name": "P/E Ratio", "value": round(pe, 2), "rating": "FAIR", "note": "P/E between 15-25 — fairly valued"})
            score += 1
        elif pe < 40:
            metrics.append({"name": "P/E Ratio", "value": round(pe, 2), "rating": "PREMIUM", "note": "P/E between 25-40 — growth premium"})
        else:
            metrics.append({"name": "P/E Ratio", "value": round(pe, 2), "rating": "OVERVALUED", "note": f"P/E above 40 — potentially overvalued"})
            score -= 1

    forward_pe = info.get("forwardPE")
    trailing_pe = info.get("trailingPE")
    if forward_pe and trailing_pe and forward_pe > 0 and trailing_pe > 0:
        if forward_pe < trailing_pe * 0.85:
            metrics.append({"name": "Forward P/E vs Trailing", "value": round(forward_pe, 2), "rating": "POSITIVE", "note": "Forward P/E significantly lower — earnings growth expected"})
            score += 1

    # Price to Book
    pb = info.get("priceToBook")
    if pb is not None:
        if pb < 1:
            metrics.append({"name": "P/B Ratio", "value": round(pb, 2), "rating": "UNDERVALUED", "note": "Trading below book value"})
            score += 1
        elif pb < 3:
            metrics.append({"name": "P/B Ratio", "value": round(pb, 2), "rating": "FAIR", "note": "Reasonable price to book"})
        else:
            metrics.append({"name": "P/B Ratio", "value": round(pb, 2), "rating": "PREMIUM", "note": "High price to book ratio"})

    # PEG Ratio
    peg = info.get("pegRatio")
    if peg is not None and peg > 0:
        if peg < 1:
            metrics.append({"name": "PEG Ratio", "value": round(peg, 2), "rating": "UNDERVALUED", "note": "PEG below 1 — growth at a reasonable price"})
            score += 2
        elif peg < 2:
            metrics.append({"name": "PEG Ratio", "value": round(peg, 2), "rating": "FAIR", "note": "PEG between 1-2 — fairly priced for growth"})
        else:
            metrics.append({"name": "PEG Ratio", "value": round(peg, 2), "rating": "OVERVALUED", "note": "PEG above 2 — expensive for growth rate"})
            score -= 1

    # --- Profitability ---
    profit_margin = info.get("profitMargins")
    if profit_margin is not None:
        pct = profit_margin * 100
        if pct > 20:
            metrics.append({"name": "Profit Margin", "value": f"{pct:.1f}%", "rating": "EXCELLENT", "note": "Strong profitability above 20%"})
            score += 2
        elif pct > 10:
            metrics.append({"name": "Profit Margin", "value": f"{pct:.1f}%", "rating": "GOOD", "note": "Healthy profit margin"})
            score += 1
        elif pct > 0:
            metrics.append({"name": "Profit Margin", "value": f"{pct:.1f}%", "rating": "LOW", "note": "Thin profit margin"})
        else:
            metrics.append({"name": "Profit Margin", "value": f"{pct:.1f}%", "rating": "NEGATIVE", "note": "Company is losing money"})
            score -= 1

    roe = info.get("returnOnEquity")
    if roe is not None:
        pct = roe * 100
        if pct > 20:
            metrics.append({"name": "Return on Equity", "value": f"{pct:.1f}%", "rating": "EXCELLENT", "note": "Outstanding return on equity"})
            score += 1
        elif pct > 10:
            metrics.append({"name": "Return on Equity", "value": f"{pct:.1f}%", "rating": "GOOD", "note": "Solid return on equity"})
            score += 1
        elif pct > 0:
            metrics.append({"name": "Return on Equity", "value": f"{pct:.1f}%", "rating": "LOW", "note": "Below-average return on equity"})

    # --- Growth ---
    rev_growth = info.get("revenueGrowth")
    if rev_growth is not None:
        pct = rev_growth * 100
        if pct > 20:
            metrics.append({"name": "Revenue Growth", "value": f"{pct:.1f}%", "rating": "HIGH", "note": "Strong revenue growth above 20%"})
            score += 2
        elif pct > 5:
            metrics.append({"name": "Revenue Growth", "value": f"{pct:.1f}%", "rating": "MODERATE", "note": "Steady revenue growth"})
            score += 1
        elif pct > 0:
            metrics.append({"name": "Revenue Growth", "value": f"{pct:.1f}%", "rating": "LOW", "note": "Slow revenue growth"})
        else:
            metrics.append({"name": "Revenue Growth", "value": f"{pct:.1f}%", "rating": "DECLINING", "note": "Revenue is declining"})
            score -= 1

    earnings_growth = info.get("earningsGrowth")
    if earnings_growth is not None:
        pct = earnings_growth * 100
        if pct > 20:
            metrics.append({"name": "Earnings Growth", "value": f"{pct:.1f}%", "rating": "HIGH", "note": "Strong earnings growth"})
            score += 1
        elif pct < -10:
            metrics.append({"name": "Earnings Growth", "value": f"{pct:.1f}%", "rating": "DECLINING", "note": "Significant earnings decline"})
            score -= 1

    # --- Financial Health ---
    debt_equity = info.get("debtToEquity")
    if debt_equity is not None:
        de = debt_equity / 100 if debt_equity > 10 else debt_equity
        if de < 0.5:
            metrics.append({"name": "Debt/Equity", "value": round(de, 2), "rating": "LOW RISK", "note": "Conservative debt levels"})
            score += 1
        elif de < 1.5:
            metrics.append({"name": "Debt/Equity", "value": round(de, 2), "rating": "MODERATE", "note": "Manageable debt levels"})
        else:
            metrics.append({"name": "Debt/Equity", "value": round(de, 2), "rating": "HIGH RISK", "note": "High debt burden"})
            score -= 1

    current_ratio = info.get("currentRatio")
    if current_ratio is not None:
        if current_ratio > 2:
            metrics.append({"name": "Current Ratio", "value": round(current_ratio, 2), "rating": "STRONG", "note": "Excellent short-term liquidity"})
            score += 1
        elif current_ratio > 1:
            metrics.append({"name": "Current Ratio", "value": round(current_ratio, 2), "rating": "ADEQUATE", "note": "Adequate liquidity"})
        else:
            metrics.append({"name": "Current Ratio", "value": round(current_ratio, 2), "rating": "WEAK", "note": "Potential liquidity concerns"})
            score -= 1

    # --- Dividends ---
    div_yield = info.get("dividendYield")
    if div_yield is not None and div_yield > 0:
        pct = div_yield * 100
        if pct > 4:
            metrics.append({"name": "Dividend Yield", "value": f"{pct:.2f}%", "rating": "HIGH", "note": "Attractive dividend yield — verify sustainability"})
            score += 1
        elif pct > 2:
            metrics.append({"name": "Dividend Yield", "value": f"{pct:.2f}%", "rating": "MODERATE", "note": "Decent dividend income"})
            score += 1
        else:
            metrics.append({"name": "Dividend Yield", "value": f"{pct:.2f}%", "rating": "LOW", "note": "Modest dividend"})

    # --- Market Cap Category ---
    market_cap = info.get("marketCap")
    if market_cap:
        if market_cap > 200e9:
            cap_cat = "Mega Cap"
        elif market_cap > 10e9:
            cap_cat = "Large Cap"
        elif market_cap > 2e9:
            cap_cat = "Mid Cap"
        elif market_cap > 300e6:
            cap_cat = "Small Cap"
        else:
            cap_cat = "Micro Cap"
        cap_str = _format_market_cap(market_cap)
        metrics.append({"name": "Market Cap", "value": cap_str, "rating": cap_cat, "note": f"{cap_cat} company"})

    # --- Overall ---
    if score >= 6:
        overall = "STRONG BUY"
    elif score >= 3:
        overall = "BUY"
    elif score <= -3:
        overall = "SELL"
    elif score <= -1:
        overall = "UNDERPERFORM"
    else:
        overall = "HOLD"

    return {
        "overall": overall,
        "score": score,
        "metrics": metrics,
        "summary": _fundamental_summary(overall, metrics)
    }


def _format_market_cap(cap: float) -> str:
    if cap >= 1e12:
        return f"${cap/1e12:.2f}T"
    elif cap >= 1e9:
        return f"${cap/1e9:.2f}B"
    elif cap >= 1e6:
        return f"${cap/1e6:.2f}M"
    return f"${cap:,.0f}"


def _fundamental_summary(overall: str, metrics: list) -> str:
    strengths = [m["name"] for m in metrics if m["rating"] in ("EXCELLENT", "UNDERVALUED", "HIGH", "STRONG", "LOW RISK", "POSITIVE")]
    weaknesses = [m["name"] for m in metrics if m["rating"] in ("OVERVALUED", "NEGATIVE", "DECLINING", "HIGH RISK", "WEAK")]

    parts = []
    if strengths:
        parts.append(f"Strengths: {', '.join(strengths)}")
    if weaknesses:
        parts.append(f"Concerns: {', '.join(weaknesses)}")

    return ". ".join(parts) if parts else "Fundamental analysis completed."
