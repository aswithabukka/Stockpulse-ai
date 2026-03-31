"""
Live Macroeconomic Analysis Engine
Everything here is pulled in real-time — no hardcoded descriptions.
Uses yfinance for market data and derives macro conditions from price action.
"""

import yfinance as yf
import numpy as np
from datetime import datetime, timedelta


# Sector mapping for stock impact analysis
SECTOR_MAP = {
    "Technology": ["AAPL", "MSFT", "GOOGL", "META", "NVDA", "AMD", "CRM", "ORCL", "ADBE", "INTC", "CSCO", "IBM", "QCOM", "AVGO", "TXN"],
    "Semiconductors": ["NVDA", "AMD", "INTC", "AVGO", "QCOM", "TXN", "MU", "AMAT", "LRCX", "KLAC", "TSM", "ASML"],
    "Consumer Discretionary": ["AMZN", "TSLA", "HD", "NKE", "SBUX", "MCD", "TGT", "LOW"],
    "Financials": ["JPM", "BAC", "GS", "MS", "WFC", "C", "BRK-B", "V", "MA", "AXP"],
    "Healthcare": ["JNJ", "UNH", "PFE", "ABBV", "MRK", "LLY", "TMO", "ABT", "BMY", "AMGN"],
    "Energy": ["XOM", "CVX", "COP", "SLB", "EOG", "OXY", "VLO", "PSX"],
    "Industrials": ["BA", "CAT", "HON", "UPS", "GE", "MMM", "RTX", "LMT", "DE"],
    "Consumer Staples": ["PG", "KO", "PEP", "WMT", "COST", "CL", "MDLZ"],
    "Utilities": ["NEE", "DUK", "SO", "D", "AEP", "EXC", "SRE"],
    "Real Estate": ["AMT", "PLD", "CCI", "EQIX", "SPG", "O", "PSA"],
    "Materials": ["LIN", "APD", "ECL", "SHW", "DD", "NEM", "FCX"],
    "Defense": ["LMT", "RTX", "NOC", "GD", "BA", "HII"],
    "Cybersecurity": ["CRWD", "PANW", "FTNT", "ZS", "S"],
}


def get_live_macro_data() -> dict:
    """Pull all macro indicators live from Yahoo Finance."""
    data = {}

    # --- VIX (Fear Index) ---
    try:
        vix = yf.Ticker("^VIX")
        vix_hist = vix.history(period="1mo")
        if not vix_hist.empty:
            current = float(vix_hist["Close"].iloc[-1])
            prev_week = float(vix_hist["Close"].iloc[-5]) if len(vix_hist) >= 5 else current
            avg_30d = float(vix_hist["Close"].mean())
            data["vix"] = {
                "value": round(current, 2),
                "change_1w": round(current - prev_week, 2),
                "avg_30d": round(avg_30d, 2),
                "trend": "RISING" if current > prev_week * 1.1 else "FALLING" if current < prev_week * 0.9 else "STABLE"
            }
    except Exception:
        pass

    # --- 10-Year Treasury Yield ---
    try:
        tny = yf.Ticker("^TNX")
        tny_hist = tny.history(period="1mo")
        if not tny_hist.empty:
            current = float(tny_hist["Close"].iloc[-1])
            prev_month = float(tny_hist["Close"].iloc[0])
            data["treasury_10y"] = {
                "value": round(current, 3),
                "change_1m": round(current - prev_month, 3),
                "trend": "RISING" if current > prev_month + 0.1 else "FALLING" if current < prev_month - 0.1 else "STABLE"
            }
    except Exception:
        pass

    # --- 2-Year Treasury (for yield curve) ---
    try:
        t2y = yf.Ticker("^IRX")  # 13-week T-bill as proxy
        t2y_hist = t2y.history(period="5d")
        if not t2y_hist.empty:
            data["treasury_short"] = {"value": round(float(t2y_hist["Close"].iloc[-1]), 3)}
    except Exception:
        pass

    # --- US Dollar Index (via UUP ETF) ---
    try:
        uup = yf.Ticker("UUP")
        uup_hist = uup.history(period="3mo")
        if not uup_hist.empty:
            current = float(uup_hist["Close"].iloc[-1])
            month_ago = float(uup_hist["Close"].iloc[-22]) if len(uup_hist) >= 22 else current
            three_mo = float(uup_hist["Close"].iloc[0])
            data["dollar"] = {
                "value": round(current, 2),
                "change_1m_pct": round((current / month_ago - 1) * 100, 2),
                "change_3m_pct": round((current / three_mo - 1) * 100, 2),
                "trend": "STRENGTHENING" if current > month_ago * 1.01 else "WEAKENING" if current < month_ago * 0.99 else "STABLE"
            }
    except Exception:
        pass

    # --- Gold (safe haven) ---
    try:
        gold = yf.Ticker("GLD")
        gold_hist = gold.history(period="3mo")
        if not gold_hist.empty:
            current = float(gold_hist["Close"].iloc[-1])
            month_ago = float(gold_hist["Close"].iloc[-22]) if len(gold_hist) >= 22 else current
            data["gold"] = {
                "value": round(current, 2),
                "change_1m_pct": round((current / month_ago - 1) * 100, 2),
                "trend": "RISING" if current > month_ago * 1.02 else "FALLING" if current < month_ago * 0.98 else "FLAT"
            }
    except Exception:
        pass

    # --- Oil (energy/inflation proxy) ---
    try:
        oil = yf.Ticker("USO")
        oil_hist = oil.history(period="3mo")
        if not oil_hist.empty:
            current = float(oil_hist["Close"].iloc[-1])
            month_ago = float(oil_hist["Close"].iloc[-22]) if len(oil_hist) >= 22 else current
            data["oil"] = {
                "value": round(current, 2),
                "change_1m_pct": round((current / month_ago - 1) * 100, 2),
                "trend": "RISING" if current > month_ago * 1.03 else "FALLING" if current < month_ago * 0.97 else "FLAT"
            }
    except Exception:
        pass

    # --- Bitcoin (risk appetite proxy) ---
    try:
        btc = yf.Ticker("BTC-USD")
        btc_hist = btc.history(period="1mo")
        if not btc_hist.empty:
            current = float(btc_hist["Close"].iloc[-1])
            week_ago = float(btc_hist["Close"].iloc[-7]) if len(btc_hist) >= 7 else current
            data["bitcoin"] = {
                "value": round(current, 0),
                "change_1w_pct": round((current / week_ago - 1) * 100, 2),
                "trend": "RISK ON" if current > week_ago * 1.03 else "RISK OFF" if current < week_ago * 0.97 else "NEUTRAL"
            }
    except Exception:
        pass

    # --- Major Indices ---
    indices = {"S&P 500": "^GSPC", "NASDAQ": "^IXIC", "Dow Jones": "^DJI", "Russell 2000": "^RUT"}
    data["indices"] = {}
    for name, symbol in indices.items():
        try:
            idx = yf.Ticker(symbol)
            hist = idx.history(period="1mo")
            if not hist.empty and len(hist) > 1:
                current = float(hist["Close"].iloc[-1])
                prev_day = float(hist["Close"].iloc[-2])
                month_ago = float(hist["Close"].iloc[0])
                data["indices"][name] = {
                    "value": round(current, 2),
                    "change_1d_pct": round((current / prev_day - 1) * 100, 2),
                    "change_1m_pct": round((current / month_ago - 1) * 100, 2),
                }
        except Exception:
            pass

    data["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return data


def analyze_macro_conditions(live_data: dict) -> list:
    """
    Generate dynamic macro factor analysis from live data.
    No hardcoded opinions — everything derived from price action.
    """
    factors = []

    # --- Interest Rates ---
    t10y = live_data.get("treasury_10y", {})
    if t10y:
        val = t10y["value"]
        trend = t10y["trend"]
        if val > 4.5:
            status = "HIGH"
            desc = f"10Y Treasury at {val}% — high rates pressure growth stocks and real estate. Favors cash-rich companies and banks."
            severity = 8
        elif val > 3.5:
            status = "MODERATE"
            desc = f"10Y Treasury at {val}% — rates are moderate. Balanced environment for equities."
            severity = 5
        else:
            status = "LOW"
            desc = f"10Y Treasury at {val}% — low rates support equity valuations, especially growth and tech."
            severity = 3

        if trend == "RISING":
            desc += " Rates are rising — headwind for bonds and rate-sensitive sectors."
            severity = min(10, severity + 1)
        elif trend == "FALLING":
            desc += " Rates are falling — tailwind for equities and real estate."
            severity = max(1, severity - 1)

        affected = {
            "positive": ["Financials"] if val > 4 else ["Technology", "Real Estate", "Growth"],
            "negative": ["Real Estate", "Utilities"] if val > 4 else ["Financials"],
            "neutral": ["Healthcare", "Consumer Staples"]
        }
        factors.append({"factor": "Interest Rates", "status": status, "description": desc, "severity": severity, "affected_sectors": affected, "trend": trend, "value": f"{val}%"})

    # --- Volatility (VIX) ---
    vix = live_data.get("vix", {})
    if vix:
        val = vix["value"]
        trend = vix["trend"]
        if val < 15:
            status = "LOW FEAR"
            desc = f"VIX at {val} — markets are complacent. Good for steady growth, but complacency can precede corrections."
            severity = 2
        elif val < 20:
            status = "NORMAL"
            desc = f"VIX at {val} — normal volatility. Standard risk environment."
            severity = 4
        elif val < 30:
            status = "ELEVATED"
            desc = f"VIX at {val} — elevated fear. Expect wider swings. Size positions smaller."
            severity = 7
        else:
            status = "EXTREME FEAR"
            desc = f"VIX at {val} — extreme fear. Historically, extreme VIX readings are contrarian buy signals for the brave."
            severity = 9

        if trend == "RISING":
            desc += " VIX is rising — fear increasing."
        elif trend == "FALLING":
            desc += " VIX is falling — fear subsiding."

        factors.append({"factor": "Market Volatility (VIX)", "status": status, "description": desc, "severity": severity, "affected_sectors": {"positive": [], "negative": [], "neutral": []}, "trend": trend, "value": str(val)})

    # --- US Dollar ---
    dollar = live_data.get("dollar", {})
    if dollar:
        trend = dollar["trend"]
        chg = dollar["change_1m_pct"]
        if trend == "STRENGTHENING":
            status = "STRONG DOLLAR"
            desc = f"Dollar up {chg}% this month. Strong dollar hurts US exporters and multinationals with foreign revenue. Benefits importers."
            severity = 6
            affected = {"positive": ["Domestic Services", "Import-Heavy Retail"], "negative": ["Technology", "Industrials", "Materials"], "neutral": ["Healthcare", "Utilities"]}
        elif trend == "WEAKENING":
            status = "WEAK DOLLAR"
            desc = f"Dollar down {abs(chg)}% this month. Weak dollar boosts exporters and makes US assets cheaper for foreign buyers."
            severity = 5
            affected = {"positive": ["Technology", "Industrials", "Materials"], "negative": ["Import-Heavy Retail"], "neutral": ["Healthcare", "Utilities"]}
        else:
            status = "STABLE"
            desc = f"Dollar roughly flat this month ({chg}%). Neutral currency impact."
            severity = 3
            affected = {"positive": [], "negative": [], "neutral": []}
        factors.append({"factor": "US Dollar", "status": status, "description": desc, "severity": severity, "affected_sectors": affected, "trend": trend, "value": f"{chg}% (1M)"})

    # --- Gold (safe haven demand) ---
    gold = live_data.get("gold", {})
    if gold:
        trend = gold["trend"]
        chg = gold["change_1m_pct"]
        if trend == "RISING":
            status = "SAFE HAVEN BID"
            desc = f"Gold up {chg}% this month. Money flowing to safety — risk-off signal. Often precedes or accompanies equity weakness."
            severity = 7
            affected = {"positive": ["Materials", "Mining"], "negative": ["Growth", "Technology"], "neutral": ["Healthcare"]}
        elif trend == "FALLING":
            status = "RISK ON"
            desc = f"Gold down {abs(chg)}% this month. Money leaving safe havens — risk-on signal. Good for equities."
            severity = 3
            affected = {"positive": ["Technology", "Consumer Discretionary"], "negative": ["Materials"], "neutral": []}
        else:
            status = "NEUTRAL"
            desc = f"Gold flat this month ({chg}%). No strong safe haven signal."
            severity = 4
            affected = {"positive": [], "negative": [], "neutral": []}
        factors.append({"factor": "Gold (Safe Haven)", "status": status, "description": desc, "severity": severity, "affected_sectors": affected, "trend": trend, "value": f"${gold['value']} ({chg}%)"})

    # --- Oil (inflation/energy) ---
    oil = live_data.get("oil", {})
    if oil:
        trend = oil["trend"]
        chg = oil["change_1m_pct"]
        if trend == "RISING":
            status = "RISING"
            desc = f"Oil up {chg}% this month. Rising oil is inflationary — hurts consumers and transport, helps energy companies."
            severity = 6
            affected = {"positive": ["Energy"], "negative": ["Consumer Discretionary", "Industrials", "Airlines"], "neutral": ["Technology"]}
        elif trend == "FALLING":
            status = "FALLING"
            desc = f"Oil down {abs(chg)}% this month. Falling oil is deflationary — helps consumers, hurts energy sector."
            severity = 4
            affected = {"positive": ["Consumer Discretionary", "Airlines", "Industrials"], "negative": ["Energy"], "neutral": ["Technology"]}
        else:
            status = "STABLE"
            desc = f"Oil roughly flat ({chg}%). Neutral energy impact."
            severity = 3
            affected = {"positive": [], "negative": [], "neutral": []}
        factors.append({"factor": "Oil Prices", "status": status, "description": desc, "severity": severity, "affected_sectors": affected, "trend": trend, "value": f"${oil['value']} ({chg}%)"})

    # --- Bitcoin (risk appetite) ---
    btc = live_data.get("bitcoin", {})
    if btc:
        trend = btc["trend"]
        chg = btc["change_1w_pct"]
        if trend == "RISK ON":
            status = "RISK APPETITE"
            desc = f"Bitcoin up {chg}% this week. Crypto strength signals broad risk appetite — money chasing high-beta assets."
            severity = 4
        elif trend == "RISK OFF":
            status = "RISK AVERSION"
            desc = f"Bitcoin down {abs(chg)}% this week. Crypto weakness signals risk aversion — defensive positioning advised."
            severity = 6
        else:
            status = "NEUTRAL"
            desc = f"Bitcoin roughly flat this week ({chg}%). No strong risk signal from crypto."
            severity = 3
        factors.append({"factor": "Crypto Sentiment", "status": status, "description": desc, "severity": severity, "affected_sectors": {"positive": [], "negative": [], "neutral": []}, "trend": trend, "value": f"${btc['value']:,.0f} ({chg}%)"})

    # --- Market Breadth (from indices) ---
    indices = live_data.get("indices", {})
    if indices:
        up_count = sum(1 for v in indices.values() if v.get("change_1d_pct", 0) > 0)
        total = len(indices)
        if total > 0:
            breadth_pct = up_count / total * 100
            if breadth_pct >= 75:
                status = "BROAD RALLY"
                desc = f"{up_count}/{total} major indices up today. Broad market strength — healthy advance."
                severity = 3
            elif breadth_pct >= 50:
                status = "MIXED"
                desc = f"{up_count}/{total} major indices up today. Mixed breadth — selective environment."
                severity = 5
            else:
                status = "BROAD DECLINE"
                desc = f"Only {up_count}/{total} major indices up today. Broad weakness — defensive posture."
                severity = 7
            factors.append({"factor": "Market Breadth", "status": status, "description": desc, "severity": severity, "affected_sectors": {"positive": [], "negative": [], "neutral": []}, "trend": "", "value": f"{up_count}/{total} indices up"})

    return factors


def get_macro_analysis(ticker: str = None, sector: str = None) -> dict:
    """Get fully live macro analysis, optionally filtered for a specific stock."""
    live_data = get_live_macro_data()
    factors = analyze_macro_conditions(live_data)

    # Determine impact on specific stock/sector
    if ticker and not sector:
        sector = _get_sector_for_ticker(ticker)

    overall_impact = 0
    for factor in factors:
        impact = "NEUTRAL"
        impact_score = 0
        affected = factor.get("affected_sectors", {})

        if sector:
            if sector in affected.get("positive", []):
                impact = "POSITIVE"
                impact_score = factor["severity"] * 0.5
            elif sector in affected.get("negative", []):
                impact = "NEGATIVE"
                impact_score = -factor["severity"] * 0.5
            else:
                # Check by ticker
                for pos_sector in affected.get("positive", []):
                    if ticker and ticker in SECTOR_MAP.get(pos_sector, []):
                        impact = "POSITIVE"
                        impact_score = factor["severity"] * 0.5
                        break
                for neg_sector in affected.get("negative", []):
                    if ticker and ticker in SECTOR_MAP.get(neg_sector, []):
                        impact = "NEGATIVE"
                        impact_score = -factor["severity"] * 0.5
                        break

        factor["impact_on_stock"] = impact
        overall_impact += impact_score

    # Overall outlook
    if overall_impact > 5:
        outlook = "FAVORABLE"
    elif overall_impact > 0:
        outlook = "SLIGHTLY FAVORABLE"
    elif overall_impact < -5:
        outlook = "UNFAVORABLE"
    elif overall_impact < 0:
        outlook = "SLIGHTLY UNFAVORABLE"
    else:
        outlook = "NEUTRAL"

    return {
        "outlook": outlook,
        "impact_score": round(overall_impact, 1),
        "factors": factors,
        "sector": sector or "Unknown",
        "live_data": live_data,
        "summary": f"Macro environment is {outlook.lower()} for this stock based on live market data as of {live_data.get('timestamp', 'now')}."
    }


def get_market_indicators() -> dict:
    """Get market indicators — now pulled from the live macro data."""
    live = get_live_macro_data()
    indicators = {}

    # VIX
    vix = live.get("vix", {})
    if vix:
        val = vix["value"]
        indicators["vix"] = {
            "value": val,
            "status": "LOW FEAR" if val < 15 else "MODERATE" if val < 25 else "HIGH FEAR" if val < 35 else "EXTREME FEAR",
            "description": "CBOE Volatility Index"
        }

    # Treasury
    t10 = live.get("treasury_10y", {})
    if t10:
        indicators["treasury_10y"] = {
            "value": t10["value"],
            "status": t10["trend"],
            "description": "10-Year US Treasury Yield"
        }

    # Indices
    for name, vals in live.get("indices", {}).items():
        key = name.lower().replace(" ", "_").replace("&", "")
        indicators[key] = {
            "value": vals["value"],
            "change_1m": vals["change_1m_pct"],
            "status": "UP" if vals["change_1m_pct"] > 0 else "DOWN",
            "description": f"{name} — 1-month change"
        }

    return indicators


def calculate_fear_greed(live_data: dict = None) -> dict:
    """
    Composite Fear & Greed gauge — derived from live market data.
    Scale: 0 (Extreme Fear) to 100 (Extreme Greed).
    """
    if not live_data:
        live_data = get_live_macro_data()

    components = []
    score = 50  # Start neutral

    # 1. VIX Level (inverted — low VIX = greed, high VIX = fear)
    vix = live_data.get("vix", {})
    if vix:
        val = vix["value"]
        if val < 12:
            vix_score = 95
        elif val < 15:
            vix_score = 80
        elif val < 20:
            vix_score = 60
        elif val < 25:
            vix_score = 40
        elif val < 30:
            vix_score = 20
        else:
            vix_score = 5
        components.append({"name": "VIX Level", "score": vix_score, "detail": f"VIX at {val}"})

    # 2. Market Momentum (S&P 500 1-month return)
    sp500 = live_data.get("indices", {}).get("S&P 500", {})
    if sp500:
        ret = sp500.get("change_1m_pct", 0)
        mom_score = max(0, min(100, 50 + ret * 8))
        components.append({"name": "Market Momentum", "score": round(mom_score), "detail": f"S&P 500 1M: {ret:+.1f}%"})

    # 3. Safe Haven Demand (gold trend — rising gold = fear)
    gold = live_data.get("gold", {})
    if gold:
        chg = gold.get("change_1m_pct", 0)
        # Inverted: rising gold = fear
        haven_score = max(0, min(100, 50 - chg * 6))
        components.append({"name": "Safe Haven Demand", "score": round(haven_score), "detail": f"Gold 1M: {chg:+.1f}%"})

    # 4. Risk Appetite (Bitcoin trend)
    btc = live_data.get("bitcoin", {})
    if btc:
        chg = btc.get("change_1w_pct", 0)
        risk_score = max(0, min(100, 50 + chg * 4))
        components.append({"name": "Risk Appetite", "score": round(risk_score), "detail": f"BTC 1W: {chg:+.1f}%"})

    # 5. Market Breadth
    indices = live_data.get("indices", {})
    if indices:
        up = sum(1 for v in indices.values() if v.get("change_1d_pct", 0) > 0)
        breadth_score = round(up / max(len(indices), 1) * 100)
        components.append({"name": "Market Breadth", "score": breadth_score, "detail": f"{up}/{len(indices)} indices up"})

    # Composite
    if components:
        score = round(sum(c["score"] for c in components) / len(components))

    # Label
    if score >= 80:
        label = "EXTREME GREED"
    elif score >= 60:
        label = "GREED"
    elif score >= 45:
        label = "NEUTRAL"
    elif score >= 25:
        label = "FEAR"
    else:
        label = "EXTREME FEAR"

    return {
        "score": score,
        "label": label,
        "components": components,
        "description": _fear_greed_description(score, label)
    }


def _fear_greed_description(score, label):
    if score >= 75:
        return "Markets are euphoric. Historically, extreme greed often precedes pullbacks. Consider taking profits and tightening stops."
    elif score >= 55:
        return "Markets are optimistic. Good environment for quality stocks, but don't chase extended names."
    elif score >= 45:
        return "Markets are balanced. Neither fear nor greed dominating — stock-picker's market."
    elif score >= 25:
        return "Fear is elevated. Bargains may be forming. Start building watchlists of quality names at support levels."
    else:
        return "Extreme fear. Historically, this is when the best buying opportunities appear — but use position sizing and stops."


def _get_sector_for_ticker(ticker: str) -> str:
    for sector, tickers in SECTOR_MAP.items():
        if ticker.upper() in tickers:
            return sector
    try:
        info = yf.Ticker(ticker).info
        return info.get("sector", "Unknown")
    except Exception:
        return "Unknown"
