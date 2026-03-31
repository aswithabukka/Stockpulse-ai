"""
Key Price Levels Engine
Fibonacci retracements, extensions, and classic pivot points.
These are the levels institutional traders watch — ignore them at your peril.
"""

import numpy as np
import pandas as pd


def calculate_fibonacci_levels(hist: pd.DataFrame, lookback: int = 120) -> dict:
    """
    Calculate Fibonacci retracement and extension levels.
    Uses the most significant swing high/low in the lookback period.
    """
    if hist is None or hist.empty or len(hist) < 20:
        return {"available": False}

    recent = hist.tail(min(lookback, len(hist)))
    high = float(recent["High"].max())
    low = float(recent["Low"].min())
    current = float(recent["Close"].iloc[-1])

    high_idx = recent["High"].idxmax()
    low_idx = recent["Low"].idxmin()

    # Determine trend: if high came after low, we're in an uptrend
    is_uptrend = high_idx > low_idx
    diff = high - low

    if diff <= 0:
        return {"available": False}

    # Fibonacci ratios
    fib_ratios = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0]
    fib_labels = ["0% (High)" if is_uptrend else "0% (Low)",
                  "23.6%", "38.2%", "50%", "61.8%", "78.6%",
                  "100% (Low)" if is_uptrend else "100% (High)"]

    levels = []
    for ratio, label in zip(fib_ratios, fib_labels):
        if is_uptrend:
            # Retracement from high
            price = high - (diff * ratio)
        else:
            # Retracement from low
            price = low + (diff * ratio)

        # How far from current price
        distance_pct = ((price - current) / current) * 100

        levels.append({
            "label": label,
            "ratio": ratio,
            "price": round(price, 2),
            "distance": round(distance_pct, 2),
            "is_support": price < current,
            "is_resistance": price > current,
            "is_current_zone": abs(distance_pct) < 1.5
        })

    # Extension levels (for targets)
    ext_ratios = [1.272, 1.618, 2.0, 2.618]
    extensions = []
    for ratio in ext_ratios:
        if is_uptrend:
            price = high + (diff * (ratio - 1))
        else:
            price = low - (diff * (ratio - 1))

        distance_pct = ((price - current) / current) * 100
        extensions.append({
            "label": f"{ratio * 100:.1f}%",
            "price": round(price, 2),
            "distance": round(distance_pct, 2)
        })

    # Find nearest support and resistance from Fib levels
    supports = [l for l in levels if l["is_support"]]
    resistances = [l for l in levels if l["is_resistance"]]
    nearest_support = supports[-1] if supports else None
    nearest_resistance = resistances[0] if resistances else None

    # Current zone assessment
    zone = _assess_fib_zone(current, levels, is_uptrend)

    return {
        "available": True,
        "trend": "UPTREND" if is_uptrend else "DOWNTREND",
        "swing_high": round(high, 2),
        "swing_low": round(low, 2),
        "current_price": round(current, 2),
        "levels": levels,
        "extensions": extensions,
        "nearest_support": nearest_support,
        "nearest_resistance": nearest_resistance,
        "zone": zone,
        "summary": _fib_summary(zone, nearest_support, nearest_resistance, is_uptrend)
    }


def calculate_pivot_points(hist: pd.DataFrame) -> dict:
    """
    Classic pivot points from the previous trading day.
    R3/R2/R1/Pivot/S1/S2/S3 — the levels floor traders live and die by.
    """
    if hist is None or hist.empty or len(hist) < 2:
        return {"available": False}

    # Use previous day's OHLC
    prev = hist.iloc[-2]
    current_price = float(hist["Close"].iloc[-1])

    h = float(prev["High"])
    l = float(prev["Low"])
    c = float(prev["Close"])

    pivot = (h + l + c) / 3

    # Classic pivot points
    r1 = 2 * pivot - l
    s1 = 2 * pivot - h
    r2 = pivot + (h - l)
    s2 = pivot - (h - l)
    r3 = h + 2 * (pivot - l)
    s3 = l - 2 * (h - pivot)

    points = [
        {"label": "R3", "price": round(r3, 2), "type": "resistance"},
        {"label": "R2", "price": round(r2, 2), "type": "resistance"},
        {"label": "R1", "price": round(r1, 2), "type": "resistance"},
        {"label": "Pivot", "price": round(pivot, 2), "type": "pivot"},
        {"label": "S1", "price": round(s1, 2), "type": "support"},
        {"label": "S2", "price": round(s2, 2), "type": "support"},
        {"label": "S3", "price": round(s3, 2), "type": "support"},
    ]

    # Where is price relative to pivot?
    if current_price > r2:
        position = "ABOVE R2 — strong bullish, watch for exhaustion"
    elif current_price > r1:
        position = "BETWEEN R1-R2 — bullish, R2 is next target"
    elif current_price > pivot:
        position = "ABOVE PIVOT — mild bullish bias"
    elif current_price > s1:
        position = "BELOW PIVOT — mild bearish bias"
    elif current_price > s2:
        position = "BETWEEN S1-S2 — bearish, watch S2 for support"
    else:
        position = "BELOW S2 — deep bearish, watch for bounce at S3"

    return {
        "available": True,
        "points": points,
        "current_price": round(current_price, 2),
        "position": position
    }


def _assess_fib_zone(current, levels, is_uptrend):
    """Assess where price sits relative to Fibonacci levels."""
    for level in levels:
        if level["is_current_zone"]:
            ratio = level["ratio"]
            if ratio in (0.382, 0.5):
                return {
                    "zone": f"At {level['label']} retracement",
                    "significance": "HIGH",
                    "note": "This is a key retracement zone. Institutional traders watch 38.2-50% levels closely."
                }
            elif ratio == 0.618:
                return {
                    "zone": f"At {level['label']} retracement (Golden Ratio)",
                    "significance": "CRITICAL",
                    "note": "The 61.8% level is the golden ratio — the most watched Fibonacci level. Make-or-break zone."
                }
            elif ratio == 0.236:
                return {
                    "zone": f"At {level['label']} retracement",
                    "significance": "MODERATE",
                    "note": "Shallow retracement — trend is strong if this holds."
                }
            elif ratio == 0.786:
                return {
                    "zone": f"At {level['label']} retracement",
                    "significance": "HIGH",
                    "note": "Deep retracement — trend may be reversing if this breaks."
                }

    return {
        "zone": "Between levels",
        "significance": "LOW",
        "note": "Price is between major Fibonacci levels. Watch for approach to nearest level."
    }


def _fib_summary(zone, nearest_support, nearest_resistance, is_uptrend):
    trend = "uptrend" if is_uptrend else "downtrend"
    parts = [f"Price is in a {trend}."]

    if zone["significance"] in ("HIGH", "CRITICAL"):
        parts.append(zone["note"])

    if nearest_support:
        parts.append(f"Nearest Fib support: ${nearest_support['price']} ({nearest_support['label']}).")
    if nearest_resistance:
        parts.append(f"Nearest Fib resistance: ${nearest_resistance['price']} ({nearest_resistance['label']}).")

    return " ".join(parts)
