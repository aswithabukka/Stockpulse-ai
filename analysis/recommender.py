"""
Stock Recommendation Engine
Combines technical, fundamental, sentiment, macro, and risk analysis
into actionable recommendations with market regime awareness.

A 20-year trader knows: context is everything. A buy signal in a bear market
is not the same as a buy signal in a bull market.
"""

from datetime import datetime
import yfinance as yf
import numpy as np


def generate_recommendation(
    ticker: str,
    technical: dict,
    fundamental: dict,
    sentiment: dict,
    macro: dict,
    price_data: dict = None,
    risk_metrics: dict = None,
    earnings_info: dict = None
) -> dict:
    """Generate a comprehensive recommendation combining all analyses."""

    # Detect market regime first — this changes everything
    regime = detect_market_regime()

    # Adjust weights based on market regime
    weights = _get_regime_weights(regime)

    # Convert each component to a -10 to +10 scale
    scores = {}

    # Technical score
    tech_score = technical.get("score", 0)
    scores["technical"] = max(min(tech_score, 10), -10)

    # Fundamental score
    fund_score = fundamental.get("score", 0)
    scores["fundamental"] = max(min(fund_score * 1.2, 10), -10)

    # Sentiment score
    sent_score = sentiment.get("sentiment_score", 0)
    scores["sentiment"] = max(min(sent_score * 15, 10), -10)

    # Macro score
    macro_score = macro.get("impact_score", 0)
    scores["macro"] = max(min(macro_score, 10), -10)

    # Risk adjustment — penalize high-risk stocks
    risk_adjustment = 0
    if risk_metrics and not risk_metrics.get("error"):
        sharpe = risk_metrics.get("sharpe_ratio", 0)
        max_dd = risk_metrics.get("max_drawdown", 0)
        vol = risk_metrics.get("annualized_volatility", 25)

        # Reward good risk-adjusted returns
        if sharpe > 1:
            risk_adjustment += 1
        elif sharpe < 0:
            risk_adjustment -= 1

        # Penalize extreme drawdown
        if max_dd < -35:
            risk_adjustment -= 1.5
        elif max_dd < -25:
            risk_adjustment -= 0.5

        # Penalize extreme volatility
        if vol > 50:
            risk_adjustment -= 1

    # Earnings proximity adjustment
    earnings_adjustment = 0
    earnings_warning = None
    if earnings_info and earnings_info.get("available"):
        proximity = earnings_info.get("earnings_proximity_warning")
        if proximity == "IMMINENT":
            earnings_warning = "Earnings in <3 days — position sizing should be reduced 50%+"
            # Don't make strong calls right before earnings
            earnings_adjustment = -0.5 if scores.get("technical", 0) > 0 else 0.5
        elif proximity == "THIS WEEK":
            earnings_warning = "Earnings this week — expect elevated volatility"

    # Weighted composite score
    composite = sum(scores[k] * weights[k] for k in weights)
    composite += risk_adjustment + earnings_adjustment

    # Apply regime filter
    composite = _apply_regime_filter(composite, regime)

    # Determine recommendation
    if composite >= 3.5:
        action = "STRONG BUY"
        confidence = "HIGH"
        advice = "Strong indicators across multiple analyses support buying this stock."
    elif composite >= 1.5:
        action = "BUY"
        confidence = "MODERATE"
        advice = "Most indicators are favorable. Consider adding to portfolio on any dips."
    elif composite >= 0.5:
        action = "LEAN BUY"
        confidence = "LOW"
        advice = "Slightly favorable outlook. Consider a small position or wait for better entry."
    elif composite <= -3.5:
        action = "STRONG SELL"
        confidence = "HIGH"
        advice = "Multiple warning signals. Consider exiting or significantly reducing position."
    elif composite <= -1.5:
        action = "SELL"
        confidence = "MODERATE"
        advice = "Negative signals outweigh positives. Consider reducing exposure."
    elif composite <= -0.5:
        action = "LEAN SELL"
        confidence = "LOW"
        advice = "Slightly unfavorable outlook. Monitor closely and tighten stop-losses."
    else:
        action = "HOLD"
        confidence = "MODERATE"
        advice = "Mixed signals — no strong case for buying or selling. Maintain current position."

    # Override advice if earnings imminent
    if earnings_warning:
        advice += f" NOTE: {earnings_warning}"

    # Build detailed reasoning
    reasoning = []
    tech_overall = technical.get("overall", "N/A")
    reasoning.append(f"Technical Analysis ({tech_overall}): {technical.get('summary', 'N/A')}")
    fund_overall = fundamental.get("overall", "N/A")
    reasoning.append(f"Fundamental Analysis ({fund_overall}): {fundamental.get('summary', 'N/A')}")
    sent_overall = sentiment.get("overall_sentiment", "N/A")
    reasoning.append(f"News Sentiment ({sent_overall}): {sentiment.get('summary', 'N/A')}")
    macro_outlook = macro.get("outlook", "N/A")
    reasoning.append(f"Macro Environment ({macro_outlook}): {macro.get('summary', 'N/A')}")

    if risk_metrics and not risk_metrics.get("error"):
        reasoning.append(f"Risk Profile ({risk_metrics.get('risk_rating', {}).get('label', 'N/A')}): {risk_metrics.get('summary', '')}")

    # Risk assessment
    risk_factors = _assess_risks(technical, fundamental, sentiment, macro, risk_metrics, earnings_info)

    # Price targets
    targets = None
    if price_data:
        targets = _compute_targets(price_data, composite)

    # Timing
    timing = _suggest_timing(technical, composite, regime)

    return {
        "ticker": ticker,
        "action": action,
        "confidence": confidence,
        "composite_score": round(composite, 2),
        "component_scores": {k: round(v, 2) for k, v in scores.items()},
        "risk_adjustment": round(risk_adjustment, 2),
        "market_regime": regime,
        "advice": advice,
        "reasoning": reasoning,
        "risk_factors": risk_factors,
        "price_targets": targets,
        "timing": timing,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "disclaimer": (
            "This is algorithmic analysis for educational purposes only. "
            "It is NOT financial advice. Always do your own research and consult "
            "a qualified financial advisor before making investment decisions."
        )
    }


def detect_market_regime() -> dict:
    """
    Detect current market regime from SPY.
    Bull/Bear/Sideways — this is the SINGLE most important context for any trade.
    """
    try:
        spy = yf.Ticker("SPY")
        hist = spy.history(period="6mo")
        if hist.empty or len(hist) < 50:
            return {"regime": "UNKNOWN", "strength": 0, "description": "Insufficient data"}

        close = hist["Close"]
        current = float(close.iloc[-1])

        # SMA checks
        sma_50 = float(close.tail(50).mean())
        sma_20 = float(close.tail(20).mean())
        sma_200_data = spy.history(period="1y")["Close"]
        sma_200 = float(sma_200_data.tail(200).mean()) if len(sma_200_data) >= 200 else sma_50

        # Returns
        ret_1m = (current / float(close.iloc[-21]) - 1) * 100 if len(close) >= 21 else 0
        ret_3m = (current / float(close.iloc[-63]) - 1) * 100 if len(close) >= 63 else 0

        # Determine regime
        bullish_signals = 0
        bearish_signals = 0

        if current > sma_50:
            bullish_signals += 1
        else:
            bearish_signals += 1

        if current > sma_200:
            bullish_signals += 1
        else:
            bearish_signals += 1

        if sma_50 > sma_200:
            bullish_signals += 1
        else:
            bearish_signals += 1

        if ret_1m > 2:
            bullish_signals += 1
        elif ret_1m < -2:
            bearish_signals += 1

        if ret_3m > 5:
            bullish_signals += 1
        elif ret_3m < -5:
            bearish_signals += 1

        if bullish_signals >= 4:
            regime = "BULL"
            description = "Market is in a bull trend. SPY above key moving averages with positive momentum."
        elif bearish_signals >= 4:
            regime = "BEAR"
            description = "Market is in a bear trend. SPY below key moving averages with negative momentum."
        else:
            regime = "SIDEWAYS"
            description = "Market is range-bound. Mixed signals — be selective and patient."

        strength = max(bullish_signals, bearish_signals) - 2  # 0-3 scale

        return {
            "regime": regime,
            "strength": strength,
            "description": description,
            "spy_price": round(current, 2),
            "spy_vs_sma50": round((current / sma_50 - 1) * 100, 2),
            "spy_vs_sma200": round((current / sma_200 - 1) * 100, 2),
            "spy_1m_return": round(ret_1m, 2),
            "spy_3m_return": round(ret_3m, 2)
        }
    except Exception:
        return {"regime": "UNKNOWN", "strength": 0, "description": "Could not determine market regime"}


def _get_regime_weights(regime: dict) -> dict:
    """Adjust analysis weights based on market regime."""
    r = regime.get("regime", "UNKNOWN")

    if r == "BULL":
        # In bull markets, technicals and fundamentals matter more
        return {"technical": 0.30, "fundamental": 0.30, "sentiment": 0.20, "macro": 0.20}
    elif r == "BEAR":
        # In bear markets, macro and risk matter more — don't fight the tape
        return {"technical": 0.25, "fundamental": 0.25, "sentiment": 0.20, "macro": 0.30}
    else:
        # Sideways — balanced
        return {"technical": 0.30, "fundamental": 0.30, "sentiment": 0.20, "macro": 0.20}


def _apply_regime_filter(composite: float, regime: dict) -> float:
    """
    Apply regime filter to the composite score.
    In a bear market, buy signals need more evidence. In a bull market, sell signals do.
    """
    r = regime.get("regime", "UNKNOWN")
    strength = regime.get("strength", 0)

    if r == "BEAR" and composite > 0:
        # Reduce bullish scores in bear markets — you need STRONG conviction
        composite *= max(0.6, 1 - strength * 0.15)
    elif r == "BULL" and composite < 0:
        # Reduce bearish scores in bull markets — the trend is your friend
        composite *= max(0.6, 1 - strength * 0.15)

    return composite


def _assess_risks(technical, fundamental, sentiment, macro, risk_metrics=None, earnings_info=None) -> list:
    """Identify key risk factors."""
    risks = []

    # Technical risks
    tech_signals = technical.get("signals", [])
    for sig in tech_signals:
        if "overbought" in sig.get("reason", "").lower():
            risks.append("Technically overbought — short-term pullback possible")
        if "death cross" in sig.get("indicator", "").lower():
            risks.append("Death cross pattern — long-term bearish signal")

    # Fundamental risks
    fund_metrics = fundamental.get("metrics", [])
    for m in fund_metrics:
        if m.get("rating") == "OVERVALUED":
            risks.append(f"{m['name']} suggests overvaluation")
        if m.get("rating") == "HIGH RISK":
            risks.append(f"High {m['name']} — financial stability concern")
        if m.get("rating") == "NEGATIVE" and m["name"] == "Profit Margin":
            risks.append("Company is currently unprofitable")

    # Sentiment risks
    if sentiment.get("overall_sentiment") in ("BEARISH",):
        risks.append("Negative news sentiment — market perception is unfavorable")

    # Macro risks
    for factor in macro.get("factors", []):
        if factor.get("impact_on_stock") == "NEGATIVE" and factor.get("severity", 0) >= 7:
            risks.append(f"Macro headwind: {factor['factor']}")

    # Risk metrics
    if risk_metrics and not risk_metrics.get("error"):
        if risk_metrics.get("max_drawdown", 0) < -30:
            risks.append(f"History of severe drawdowns ({risk_metrics['max_drawdown']:.1f}%) — high pain potential")
        if risk_metrics.get("annualized_volatility", 0) > 45:
            risks.append(f"Very high volatility ({risk_metrics['annualized_volatility']:.1f}%) — not for the faint-hearted")
        if risk_metrics.get("sharpe_ratio", 0) < 0:
            risks.append("Negative Sharpe ratio — losing money on a risk-adjusted basis")
        rs = risk_metrics.get("relative_strength", {})
        if rs.get("status") == "UNDERPERFORMING":
            risks.append("Underperforming the S&P 500 — money is rotating elsewhere")

    # Earnings risk
    if earnings_info and earnings_info.get("available"):
        proximity = earnings_info.get("earnings_proximity_warning")
        if proximity in ("IMMINENT", "THIS WEEK"):
            risks.append(f"Earnings {proximity.lower()} — binary event risk. Size positions accordingly.")

    if not risks:
        risks.append("No major risk factors identified at this time")

    return risks[:8]


def _compute_targets(price_data: dict, composite: float) -> dict:
    """Estimate price targets based on analysis."""
    current = price_data.get("current_price", 0)
    support = price_data.get("support", [])
    resistance = price_data.get("resistance", [])

    if current <= 0:
        return None

    if resistance:
        upside = resistance[0]
    else:
        upside_pct = max(0.05, min(0.25, composite * 0.03))
        upside = current * (1 + upside_pct)

    if support:
        downside = support[0]
    else:
        downside_pct = max(0.05, min(0.20, abs(composite) * 0.025))
        downside = current * (1 - downside_pct)

    stop_loss = current * 0.92
    if support:
        stop_loss = min(support[-1] * 0.98, stop_loss)

    return {
        "current": round(current, 2),
        "upside_target": round(upside, 2),
        "downside_risk": round(downside, 2),
        "stop_loss": round(stop_loss, 2),
        "upside_potential": f"{((upside - current) / current * 100):.1f}%",
        "downside_risk_pct": f"{((current - downside) / current * 100):.1f}%"
    }


def _suggest_timing(technical: dict, composite: float, regime: dict) -> dict:
    """Suggest entry/exit timing with regime awareness."""
    signals = technical.get("signals", [])
    r = regime.get("regime", "UNKNOWN")

    has_oversold = any("oversold" in s.get("reason", "").lower() for s in signals)
    has_overbought = any("overbought" in s.get("reason", "").lower() for s in signals)
    has_bullish_cross = any("bullish crossover" in s.get("reason", "").lower() for s in signals)

    if composite > 2 and has_oversold:
        entry = "NOW — Strong buy signals with oversold conditions. Good entry point."
        urgency = "HIGH"
    elif composite > 1.5 and has_bullish_cross:
        entry = "SOON — Bullish crossover detected. Consider entering within days."
        urgency = "MODERATE"
    elif composite > 0.5:
        entry = "WAIT FOR DIP — Positive outlook but wait for a pullback for better entry."
        urgency = "LOW"
    elif composite < -2 and has_overbought:
        entry = "EXIT NOW — Overbought with negative outlook. Take profits."
        urgency = "HIGH"
    elif composite < -1:
        entry = "REDUCE — Consider scaling out of position."
        urgency = "MODERATE"
    else:
        entry = "PATIENCE — Mixed signals. Wait for clearer direction before acting."
        urgency = "LOW"

    # Regime overlay
    if r == "BEAR" and composite > 0:
        entry += " (Bear market — use smaller position sizes and tighter stops.)"
    elif r == "BULL" and composite < 0:
        entry += " (Bull market — consider if this is a dip to buy rather than a trend change.)"

    return {
        "suggestion": entry,
        "urgency": urgency,
        "regime_context": regime.get("description", "")
    }


def get_top_picks(analyses: list) -> list:
    """Rank and return top stock picks from multiple analyses."""
    ranked = sorted(analyses, key=lambda x: x.get("composite_score", 0), reverse=True)

    picks = []
    for i, a in enumerate(ranked[:10]):
        picks.append({
            "rank": i + 1,
            "ticker": a["ticker"],
            "action": a["action"],
            "score": a["composite_score"],
            "confidence": a["confidence"],
            "key_reason": a["reasoning"][0] if a.get("reasoning") else ""
        })

    return picks
