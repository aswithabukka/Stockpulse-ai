"""
Technical Analysis Engine
Computes RSI, MACD, Bollinger Bands, Moving Averages, Stochastic, ATR, OBV
and generates signals from each indicator.
"""

import pandas as pd
import pandas_ta as ta
import numpy as np


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add all technical indicators to a price DataFrame."""
    if df is None or df.empty or len(df) < 30:
        return df

    # Moving Averages
    df["SMA_20"] = ta.sma(df["Close"], length=20)
    df["SMA_50"] = ta.sma(df["Close"], length=50)
    df["SMA_200"] = ta.sma(df["Close"], length=200)
    df["EMA_12"] = ta.ema(df["Close"], length=12)
    df["EMA_26"] = ta.ema(df["Close"], length=26)

    # RSI
    df["RSI"] = ta.rsi(df["Close"], length=14)

    # MACD
    macd = ta.macd(df["Close"], fast=12, slow=26, signal=9)
    if macd is not None:
        df = pd.concat([df, macd], axis=1)

    # Bollinger Bands
    bbands = ta.bbands(df["Close"], length=20, std=2)
    if bbands is not None:
        df = pd.concat([df, bbands], axis=1)

    # Stochastic Oscillator
    stoch = ta.stoch(df["High"], df["Low"], df["Close"])
    if stoch is not None:
        df = pd.concat([df, stoch], axis=1)

    # ATR (Average True Range)
    df["ATR"] = ta.atr(df["High"], df["Low"], df["Close"], length=14)

    # OBV (On-Balance Volume)
    df["OBV"] = ta.obv(df["Close"], df["Volume"])

    # ADX (Average Directional Index)
    adx = ta.adx(df["High"], df["Low"], df["Close"], length=14)
    if adx is not None:
        df = pd.concat([df, adx], axis=1)

    # VWAP (Volume Weighted Average Price)
    if "Volume" in df.columns:
        df["VWAP"] = (df["Close"] * df["Volume"]).cumsum() / df["Volume"].cumsum()

    # MFI (Money Flow Index) — volume-weighted RSI, shows smart money flow
    mfi = ta.mfi(df["High"], df["Low"], df["Close"], df["Volume"], length=14)
    if mfi is not None:
        df["MFI"] = mfi

    return df


def generate_signals(df: pd.DataFrame) -> dict:
    """Generate buy/sell/hold signals from technical indicators."""
    if df is None or df.empty or len(df) < 50:
        return {"overall": "HOLD", "score": 0, "signals": [], "summary": "Insufficient data"}

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest
    signals = []
    score = 0  # Positive = bullish, negative = bearish

    # --- RSI ---
    rsi = latest.get("RSI")
    if rsi is not None and not np.isnan(rsi):
        if rsi < 30:
            signals.append({"indicator": "RSI", "value": round(rsi, 1), "signal": "BUY", "reason": f"RSI at {rsi:.1f} — oversold territory (<30)"})
            score += 2
        elif rsi > 70:
            signals.append({"indicator": "RSI", "value": round(rsi, 1), "signal": "SELL", "reason": f"RSI at {rsi:.1f} — overbought territory (>70)"})
            score -= 2
        elif rsi < 45:
            signals.append({"indicator": "RSI", "value": round(rsi, 1), "signal": "BUY", "reason": f"RSI at {rsi:.1f} — approaching oversold"})
            score += 1
        elif rsi > 55:
            signals.append({"indicator": "RSI", "value": round(rsi, 1), "signal": "HOLD", "reason": f"RSI at {rsi:.1f} — neutral-bullish zone"})
        else:
            signals.append({"indicator": "RSI", "value": round(rsi, 1), "signal": "HOLD", "reason": f"RSI at {rsi:.1f} — neutral"})

    # --- MACD ---
    macd_val = latest.get("MACD_12_26_9")
    macd_signal = latest.get("MACDs_12_26_9")
    macd_hist = latest.get("MACDh_12_26_9")
    prev_hist = prev.get("MACDh_12_26_9")
    if macd_val is not None and macd_signal is not None:
        if not np.isnan(macd_val) and not np.isnan(macd_signal):
            if macd_val > macd_signal:
                signals.append({"indicator": "MACD", "value": round(macd_val, 3), "signal": "BUY", "reason": "MACD above signal line — bullish momentum"})
                score += 1
                if macd_hist is not None and prev_hist is not None:
                    if not np.isnan(macd_hist) and not np.isnan(prev_hist):
                        if prev_hist < 0 and macd_hist > 0:
                            signals.append({"indicator": "MACD Crossover", "value": round(macd_hist, 3), "signal": "STRONG BUY", "reason": "MACD histogram crossed above zero — bullish crossover"})
                            score += 2
            else:
                signals.append({"indicator": "MACD", "value": round(macd_val, 3), "signal": "SELL", "reason": "MACD below signal line — bearish momentum"})
                score -= 1
                if macd_hist is not None and prev_hist is not None:
                    if not np.isnan(macd_hist) and not np.isnan(prev_hist):
                        if prev_hist > 0 and macd_hist < 0:
                            signals.append({"indicator": "MACD Crossover", "value": round(macd_hist, 3), "signal": "STRONG SELL", "reason": "MACD histogram crossed below zero — bearish crossover"})
                            score -= 2

    # --- Moving Average Crossovers ---
    sma20 = latest.get("SMA_20")
    sma50 = latest.get("SMA_50")
    sma200 = latest.get("SMA_200")
    price = latest["Close"]

    if sma50 is not None and sma200 is not None:
        if not np.isnan(sma50) and not np.isnan(sma200):
            if sma50 > sma200:
                signals.append({"indicator": "Golden Cross", "value": None, "signal": "BUY", "reason": "50-day SMA above 200-day SMA — long-term bullish"})
                score += 2
            else:
                signals.append({"indicator": "Death Cross", "value": None, "signal": "SELL", "reason": "50-day SMA below 200-day SMA — long-term bearish"})
                score -= 2

    if sma20 is not None and not np.isnan(sma20):
        if price > sma20:
            signals.append({"indicator": "Price vs SMA20", "value": round(float(price), 2), "signal": "BUY", "reason": f"Price above 20-day SMA — short-term bullish"})
            score += 1
        else:
            signals.append({"indicator": "Price vs SMA20", "value": round(float(price), 2), "signal": "SELL", "reason": f"Price below 20-day SMA — short-term bearish"})
            score -= 1

    # --- Bollinger Bands ---
    bbl = latest.get("BBL_20_2.0")
    bbu = latest.get("BBU_20_2.0")
    if bbl is not None and bbu is not None:
        if not np.isnan(bbl) and not np.isnan(bbu):
            if price <= bbl:
                signals.append({"indicator": "Bollinger Bands", "value": round(float(price), 2), "signal": "BUY", "reason": "Price at lower Bollinger Band — potential bounce"})
                score += 1
            elif price >= bbu:
                signals.append({"indicator": "Bollinger Bands", "value": round(float(price), 2), "signal": "SELL", "reason": "Price at upper Bollinger Band — potential pullback"})
                score -= 1

    # --- Stochastic ---
    stoch_k = latest.get("STOCHk_14_3_3")
    stoch_d = latest.get("STOCHd_14_3_3")
    if stoch_k is not None and not np.isnan(stoch_k):
        if stoch_k < 20:
            signals.append({"indicator": "Stochastic", "value": round(stoch_k, 1), "signal": "BUY", "reason": f"Stochastic %K at {stoch_k:.1f} — oversold"})
            score += 1
        elif stoch_k > 80:
            signals.append({"indicator": "Stochastic", "value": round(stoch_k, 1), "signal": "SELL", "reason": f"Stochastic %K at {stoch_k:.1f} — overbought"})
            score -= 1

    # --- ADX (Trend Strength) ---
    adx_val = latest.get("ADX_14")
    if adx_val is not None and not np.isnan(adx_val):
        trend_str = "strong" if adx_val > 25 else "weak"
        signals.append({"indicator": "ADX", "value": round(adx_val, 1), "signal": "INFO", "reason": f"ADX at {adx_val:.1f} — {trend_str} trend"})

    # --- Money Flow Index (MFI) — the real deal for smart money ---
    mfi = latest.get("MFI")
    if mfi is not None and not np.isnan(mfi):
        if mfi < 20:
            signals.append({"indicator": "MFI", "value": round(mfi, 1), "signal": "BUY", "reason": f"MFI at {mfi:.1f} — oversold with volume confirmation. Smart money may be accumulating."})
            score += 2
        elif mfi > 80:
            signals.append({"indicator": "MFI", "value": round(mfi, 1), "signal": "SELL", "reason": f"MFI at {mfi:.1f} — overbought with volume confirmation. Distribution likely."})
            score -= 2
        elif mfi < 35:
            signals.append({"indicator": "MFI", "value": round(mfi, 1), "signal": "BUY", "reason": f"MFI at {mfi:.1f} — approaching oversold with volume support."})
            score += 1

    # --- Volume Analysis ---
    if "Volume" in df.columns:
        avg_vol = df["Volume"].tail(20).mean()
        curr_vol = latest["Volume"]
        if avg_vol > 0:
            vol_ratio = curr_vol / avg_vol
            if vol_ratio > 1.5:
                signals.append({"indicator": "Volume", "value": round(vol_ratio, 2), "signal": "INFO", "reason": f"Volume {vol_ratio:.1f}x above 20-day average — high activity"})

        # Volume trend with price direction
        vol_5d = df["Volume"].tail(5).mean()
        vol_20d = df["Volume"].tail(20).mean()
        price_5d_change = (float(df["Close"].iloc[-1]) / float(df["Close"].iloc[-5]) - 1) if len(df) >= 5 else 0

        if vol_5d > vol_20d * 1.3 and price_5d_change > 0:
            signals.append({"indicator": "Volume Trend", "value": None, "signal": "BUY", "reason": "Rising volume on price advance — institutional buying"})
            score += 1
        elif vol_5d > vol_20d * 1.3 and price_5d_change < 0:
            signals.append({"indicator": "Volume Trend", "value": None, "signal": "SELL", "reason": "Rising volume on price decline — institutional selling"})
            score -= 1

    # --- Gap Detection ---
    gaps = detect_gaps(df)
    if gaps:
        latest_gap = gaps[-1]
        if latest_gap["type"] == "GAP UP" and latest_gap["days_ago"] <= 5:
            signals.append({"indicator": "Gap Up", "value": f"{latest_gap['size_pct']:.1f}%", "signal": "BUY", "reason": f"Recent gap up of {latest_gap['size_pct']:.1f}% — shows strong demand"})
            score += 1
        elif latest_gap["type"] == "GAP DOWN" and latest_gap["days_ago"] <= 5:
            signals.append({"indicator": "Gap Down", "value": f"{latest_gap['size_pct']:.1f}%", "signal": "SELL", "reason": f"Recent gap down of {latest_gap['size_pct']:.1f}% — shows selling pressure"})
            score -= 1

    # --- Overall Signal ---
    if score >= 4:
        overall = "STRONG BUY"
    elif score >= 2:
        overall = "BUY"
    elif score <= -4:
        overall = "STRONG SELL"
    elif score <= -2:
        overall = "SELL"
    else:
        overall = "HOLD"

    return {
        "overall": overall,
        "score": score,
        "signals": signals,
        "summary": _build_summary(overall, score, signals)
    }


def _build_summary(overall: str, score: int, signals: list) -> str:
    buy_count = sum(1 for s in signals if "BUY" in s["signal"])
    sell_count = sum(1 for s in signals if "SELL" in s["signal"])

    if overall in ("STRONG BUY", "BUY"):
        return f"Technical analysis is bullish with {buy_count} buy signals vs {sell_count} sell signals. Momentum and trend indicators favor upside."
    elif overall in ("STRONG SELL", "SELL"):
        return f"Technical analysis is bearish with {sell_count} sell signals vs {buy_count} buy signals. Momentum indicators suggest downside risk."
    else:
        return f"Technical analysis is mixed with {buy_count} buy and {sell_count} sell signals. Consider waiting for clearer direction."


def detect_gaps(df: pd.DataFrame, threshold: float = 1.5) -> list:
    """Detect significant price gaps (>threshold %).
    Gaps reveal institutional activity — they don't happen without big money moving."""
    if df is None or df.empty or len(df) < 2:
        return []

    gaps = []
    for i in range(1, len(df)):
        prev_close = float(df["Close"].iloc[i - 1])
        curr_open = float(df["Open"].iloc[i])

        gap_pct = ((curr_open - prev_close) / prev_close) * 100

        if abs(gap_pct) >= threshold:
            gaps.append({
                "date": df.index[i].strftime("%Y-%m-%d") if hasattr(df.index[i], 'strftime') else str(df.index[i]),
                "type": "GAP UP" if gap_pct > 0 else "GAP DOWN",
                "size_pct": round(abs(gap_pct), 2),
                "prev_close": round(prev_close, 2),
                "open": round(curr_open, 2),
                "days_ago": len(df) - 1 - i,
                "filled": _check_gap_fill(df, i, prev_close, curr_open, gap_pct > 0)
            })

    return gaps[-10:]  # Return last 10 gaps


def _check_gap_fill(df, gap_idx, prev_close, gap_open, is_gap_up):
    """Check if a gap has been filled (price returned to close the gap)."""
    for j in range(gap_idx, len(df)):
        if is_gap_up and float(df["Low"].iloc[j]) <= prev_close:
            return True
        elif not is_gap_up and float(df["High"].iloc[j]) >= prev_close:
            return True
    return False


def get_support_resistance(df: pd.DataFrame, lookback: int = 60) -> dict:
    """Compute key support and resistance levels."""
    if df is None or df.empty or len(df) < lookback:
        return {"support": [], "resistance": []}

    recent = df.tail(lookback)
    price = float(recent["Close"].iloc[-1])

    pivots_high = []
    pivots_low = []

    closes = recent["Close"].values
    for i in range(2, len(closes) - 2):
        if closes[i] > closes[i-1] and closes[i] > closes[i-2] and closes[i] > closes[i+1] and closes[i] > closes[i+2]:
            pivots_high.append(float(closes[i]))
        if closes[i] < closes[i-1] and closes[i] < closes[i-2] and closes[i] < closes[i+1] and closes[i] < closes[i+2]:
            pivots_low.append(float(closes[i]))

    support = sorted([p for p in pivots_low if p < price], reverse=True)[:3]
    resistance = sorted([p for p in pivots_high if p > price])[:3]

    return {
        "support": [round(s, 2) for s in support],
        "resistance": [round(r, 2) for r in resistance],
        "current_price": round(price, 2)
    }
