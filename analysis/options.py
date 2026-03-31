"""
Options Analysis Module
Analyzes options chains for implied volatility, put/call ratios,
unusual activity, and max pain calculations.
"""

import yfinance as yf
import numpy as np
from datetime import datetime


def analyze_options(ticker_symbol):
    """
    Full options analysis for a given ticker.
    Returns IV, put/call ratio, max pain, unusual activity, and summary.
    """
    try:
        stock = yf.Ticker(ticker_symbol)
        expirations = stock.options

        if not expirations or len(expirations) == 0:
            return {"available": False, "error": "No options data available"}

        # Use nearest expiration
        nearest_exp = expirations[0]
        # Also get a further-out expiration for comparison
        further_exp = expirations[min(2, len(expirations) - 1)]

        chain_near = stock.option_chain(nearest_exp)
        calls_near = chain_near.calls
        puts_near = chain_near.puts

        current_price = None
        try:
            hist = stock.history(period="5d")
            if not hist.empty:
                current_price = float(hist["Close"].iloc[-1])
        except Exception:
            pass

        if current_price is None:
            info = stock.info
            current_price = info.get("regularMarketPrice", info.get("previousClose", 0))

        # Put/Call ratio (by volume)
        total_call_vol = int(calls_near["volume"].sum()) if "volume" in calls_near.columns else 0
        total_put_vol = int(puts_near["volume"].sum()) if "volume" in puts_near.columns else 0
        total_call_oi = int(calls_near["openInterest"].sum()) if "openInterest" in calls_near.columns else 0
        total_put_oi = int(puts_near["openInterest"].sum()) if "openInterest" in puts_near.columns else 0

        pc_ratio_vol = round(total_put_vol / total_call_vol, 2) if total_call_vol > 0 else 0
        pc_ratio_oi = round(total_put_oi / total_call_oi, 2) if total_call_oi > 0 else 0

        # Interpret P/C ratio
        if pc_ratio_vol > 1.5:
            pc_sentiment = "VERY BEARISH"
            pc_desc = "Heavy put buying — traders expect downside"
        elif pc_ratio_vol > 1.0:
            pc_sentiment = "BEARISH"
            pc_desc = "More puts than calls — mild bearish bias"
        elif pc_ratio_vol > 0.7:
            pc_sentiment = "NEUTRAL"
            pc_desc = "Balanced put/call activity"
        elif pc_ratio_vol > 0.5:
            pc_sentiment = "BULLISH"
            pc_desc = "More calls than puts — mild bullish bias"
        else:
            pc_sentiment = "VERY BULLISH"
            pc_desc = "Heavy call buying — traders expect upside"

        # Implied Volatility (weighted average of ATM options)
        iv_calls = _get_atm_iv(calls_near, current_price)
        iv_puts = _get_atm_iv(puts_near, current_price)
        avg_iv = round((iv_calls + iv_puts) / 2 * 100, 1) if iv_calls and iv_puts else None

        # IV interpretation
        iv_level = "N/A"
        iv_desc = ""
        if avg_iv:
            if avg_iv > 80:
                iv_level = "EXTREME"
                iv_desc = "Extremely high IV — options are very expensive. Consider selling premium."
            elif avg_iv > 50:
                iv_level = "HIGH"
                iv_desc = "Elevated IV — expect large moves. Options are expensive."
            elif avg_iv > 30:
                iv_level = "MODERATE"
                iv_desc = "Normal IV range — standard options pricing."
            else:
                iv_level = "LOW"
                iv_desc = "Low IV — options are cheap. Good for buying strategies."

        # Max Pain calculation
        max_pain = _calculate_max_pain(calls_near, puts_near)

        max_pain_distance = None
        max_pain_direction = None
        if max_pain and current_price:
            max_pain_distance = round((max_pain - current_price) / current_price * 100, 1)
            if max_pain_distance > 1:
                max_pain_direction = "Price may drift UP toward max pain"
            elif max_pain_distance < -1:
                max_pain_direction = "Price may drift DOWN toward max pain"
            else:
                max_pain_direction = "Price is near max pain — expect pinning"

        # Unusual options activity (high volume relative to OI)
        unusual = _find_unusual_activity(calls_near, puts_near, current_price)

        # Most active strikes
        most_active_calls = _get_most_active(calls_near, "call", 5)
        most_active_puts = _get_most_active(puts_near, "put", 5)

        # Further-out expiration IV for term structure
        chain_far = stock.option_chain(further_exp)
        iv_far_calls = _get_atm_iv(chain_far.calls, current_price)
        iv_far_puts = _get_atm_iv(chain_far.puts, current_price)
        iv_far = round((iv_far_calls + iv_far_puts) / 2 * 100, 1) if iv_far_calls and iv_far_puts else None

        iv_term_structure = None
        if avg_iv and iv_far:
            if avg_iv > iv_far:
                iv_term_structure = "BACKWARDATION — near-term IV higher (event expected soon)"
            else:
                iv_term_structure = "CONTANGO — normal term structure"

        # Overall sentiment from options
        signals = []
        if pc_ratio_vol > 1.2:
            signals.append(-1)
        elif pc_ratio_vol < 0.7:
            signals.append(1)
        else:
            signals.append(0)

        if avg_iv and avg_iv > 60:
            signals.append(-0.5)  # High IV often precedes drops
        elif avg_iv and avg_iv < 25:
            signals.append(0.5)

        if max_pain_distance and max_pain_distance > 3:
            signals.append(0.5)
        elif max_pain_distance and max_pain_distance < -3:
            signals.append(-0.5)

        avg_signal = sum(signals) / len(signals) if signals else 0
        if avg_signal > 0.3:
            overall = "BULLISH"
        elif avg_signal < -0.3:
            overall = "BEARISH"
        else:
            overall = "NEUTRAL"

        summary_parts = [pc_desc]
        if iv_desc:
            summary_parts.append(iv_desc)
        if max_pain_direction:
            summary_parts.append(max_pain_direction)

        return {
            "available": True,
            "expirations": list(expirations[:6]),
            "nearest_expiration": nearest_exp,
            "current_price": current_price,

            "put_call_ratio": {
                "by_volume": pc_ratio_vol,
                "by_open_interest": pc_ratio_oi,
                "sentiment": pc_sentiment,
                "description": pc_desc,
                "total_call_volume": total_call_vol,
                "total_put_volume": total_put_vol,
                "total_call_oi": total_call_oi,
                "total_put_oi": total_put_oi,
            },

            "implied_volatility": {
                "atm_iv": avg_iv,
                "level": iv_level,
                "description": iv_desc,
                "far_iv": iv_far,
                "far_expiration": further_exp,
                "term_structure": iv_term_structure,
            },

            "max_pain": {
                "price": max_pain,
                "distance_pct": max_pain_distance,
                "direction": max_pain_direction,
            },

            "unusual_activity": unusual[:8],
            "most_active_calls": most_active_calls,
            "most_active_puts": most_active_puts,

            "overall_sentiment": overall,
            "summary": " ".join(summary_parts),
        }

    except Exception as e:
        return {"available": False, "error": str(e)}


def _get_atm_iv(chain, current_price):
    """Get implied volatility of the nearest ATM option."""
    if chain.empty or "impliedVolatility" not in chain.columns:
        return None
    try:
        chain = chain.copy()
        chain["distance"] = abs(chain["strike"] - current_price)
        atm = chain.nsmallest(3, "distance")
        ivs = atm["impliedVolatility"].dropna()
        return float(ivs.mean()) if len(ivs) > 0 else None
    except Exception:
        return None


def _calculate_max_pain(calls, puts):
    """
    Max pain = strike price where total dollar value of open interest
    (both puts and calls) would result in maximum loss for option holders.
    """
    try:
        all_strikes = sorted(set(calls["strike"].tolist() + puts["strike"].tolist()))
        if not all_strikes:
            return None

        min_pain = float("inf")
        max_pain_strike = None

        for test_strike in all_strikes:
            total_pain = 0

            # Call pain: for each call, if test_strike > strike, call is ITM
            for _, row in calls.iterrows():
                if test_strike > row["strike"]:
                    oi = row.get("openInterest", 0) or 0
                    total_pain += (test_strike - row["strike"]) * oi * 100

            # Put pain: for each put, if test_strike < strike, put is ITM
            for _, row in puts.iterrows():
                if test_strike < row["strike"]:
                    oi = row.get("openInterest", 0) or 0
                    total_pain += (row["strike"] - test_strike) * oi * 100

            if total_pain < min_pain:
                min_pain = total_pain
                max_pain_strike = test_strike

        return round(max_pain_strike, 2) if max_pain_strike else None
    except Exception:
        return None


def _find_unusual_activity(calls, puts, current_price):
    """Find options with volume significantly exceeding open interest."""
    unusual = []

    for chain, opt_type in [(calls, "CALL"), (puts, "PUT")]:
        if chain.empty:
            continue
        for _, row in chain.iterrows():
            vol = row.get("volume", 0) or 0
            oi = row.get("openInterest", 0) or 0
            if vol > 0 and oi > 0 and vol > oi * 2 and vol > 100:
                strike = row["strike"]
                distance = round((strike - current_price) / current_price * 100, 1) if current_price else 0
                unusual.append({
                    "type": opt_type,
                    "strike": strike,
                    "volume": int(vol),
                    "open_interest": int(oi),
                    "vol_oi_ratio": round(vol / oi, 1),
                    "distance_from_price": distance,
                    "iv": round(row.get("impliedVolatility", 0) * 100, 1),
                    "note": f"{opt_type} ${strike} — {vol:,} volume vs {oi:,} OI ({round(vol/oi, 1)}x) — {'OTM' if (opt_type == 'CALL' and strike > current_price) or (opt_type == 'PUT' and strike < current_price) else 'ITM'}"
                })

    unusual.sort(key=lambda x: x["vol_oi_ratio"], reverse=True)
    return unusual


def _get_most_active(chain, opt_type, n=5):
    """Get the most actively traded options by volume."""
    if chain.empty or "volume" not in chain.columns:
        return []

    top = chain.nlargest(n, "volume")
    results = []
    for _, row in top.iterrows():
        vol = row.get("volume", 0) or 0
        if vol == 0:
            continue
        results.append({
            "type": opt_type.upper(),
            "strike": row["strike"],
            "volume": int(vol),
            "open_interest": int(row.get("openInterest", 0) or 0),
            "last_price": round(float(row.get("lastPrice", 0) or 0), 2),
            "iv": round(float(row.get("impliedVolatility", 0) or 0) * 100, 1),
            "bid": round(float(row.get("bid", 0) or 0), 2),
            "ask": round(float(row.get("ask", 0) or 0), 2),
        })
    return results
