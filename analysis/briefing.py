"""
Morning Briefing & Smart Scanners
The stuff you'd check before the market opens every single day.
"""

import yfinance as yf
import numpy as np
import calendar as cal
from datetime import datetime, timedelta


# Stocks to scan for unusual activity (broad universe)
SCAN_UNIVERSE = [
    "SOFI", "PLTR", "HOOD", "SNAP", "NIO", "LCID", "RIVN", "SOUN", "IONQ",
    "F", "T", "PFE", "INTC", "CSCO", "BAC", "C", "WFC", "PINS",
    "DKNG", "MARA", "UBER", "LYFT", "RBLX", "AI", "MU", "DAL",
    "PYPL", "SQ", "ROKU", "DIS", "AMD", "CRWD", "NET", "NKE",
    "BA", "GE", "MRNA", "CRM", "ORCL", "V", "JNJ", "XOM",
    "AAPL", "MSFT", "GOOGL", "META", "NVDA", "AMZN", "TSLA", "NFLX",
    "COIN", "ABNB", "SHOP", "DDOG", "ENPH", "FSLR",
]

# Known economic events (updated periodically — these are scheduled well in advance)
# In production you'd pull from an API, but FOMC/CPI dates are public
ECONOMIC_CALENDAR = [
    {"date": "2026-03-26", "event": "FOMC Minutes Released", "impact": "HIGH", "description": "Federal Reserve meeting minutes — reveals rate decision thinking"},
    {"date": "2026-04-02", "event": "ISM Manufacturing PMI", "impact": "MEDIUM", "description": "Manufacturing activity gauge — above 50 = expansion"},
    {"date": "2026-04-04", "event": "Non-Farm Payrolls (Jobs Report)", "impact": "HIGH", "description": "Monthly jobs data — biggest market mover of the month"},
    {"date": "2026-04-10", "event": "CPI Inflation Report", "impact": "HIGH", "description": "Consumer Price Index — key inflation gauge the Fed watches"},
    {"date": "2026-04-11", "event": "PPI (Producer Prices)", "impact": "MEDIUM", "description": "Producer prices — leading indicator for consumer inflation"},
    {"date": "2026-04-16", "event": "Retail Sales", "impact": "MEDIUM", "description": "Consumer spending strength — 70% of GDP is consumption"},
    {"date": "2026-04-25", "event": "GDP (Q1 Advance)", "impact": "HIGH", "description": "First estimate of Q1 GDP growth — recession vs expansion"},
    {"date": "2026-04-29", "event": "JOLTS Job Openings", "impact": "MEDIUM", "description": "Labor market demand — falling openings signal cooling"},
    {"date": "2026-05-06", "event": "FOMC Rate Decision", "impact": "HIGH", "description": "Federal Reserve interest rate decision and press conference"},
    {"date": "2026-05-13", "event": "CPI Inflation Report", "impact": "HIGH", "description": "Monthly inflation data — markets will react sharply"},
    {"date": "2026-06-17", "event": "FOMC Rate Decision", "impact": "HIGH", "description": "Federal Reserve interest rate decision"},
]


def generate_morning_briefing(watchlist: list = None) -> dict:
    """
    Generate the daily morning briefing.
    What happened, what's moving, what to watch.
    """
    briefing = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "market_status": _get_market_status(),
        "overnight_moves": [],
        "watchlist_alerts": [],
        "top_movers": {"gainers": [], "losers": []},
        "summary": ""
    }

    # Overnight index moves
    for name, sym in [("S&P 500", "^GSPC"), ("NASDAQ", "^IXIC"), ("Dow", "^DJI")]:
        try:
            hist = yf.Ticker(sym).history(period="5d")
            if len(hist) >= 2:
                curr = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2])
                chg = round((curr / prev - 1) * 100, 2)
                briefing["overnight_moves"].append({"name": name, "change": chg, "price": round(curr, 2)})
        except Exception:
            pass

    # Watchlist alerts (if provided)
    if watchlist:
        for ticker in watchlist[:10]:
            try:
                stock = yf.Ticker(ticker)
                hist = stock.history(period="5d")
                if len(hist) >= 2:
                    curr = float(hist["Close"].iloc[-1])
                    prev = float(hist["Close"].iloc[-2])
                    chg = round((curr / prev - 1) * 100, 2)
                    alert = None
                    if abs(chg) > 3:
                        alert = f"{'Surged' if chg > 0 else 'Dropped'} {abs(chg)}% — significant move"
                    elif abs(chg) > 5:
                        alert = f"{'JUMPED' if chg > 0 else 'CRASHED'} {abs(chg)}% — major move!"

                    briefing["watchlist_alerts"].append({
                        "ticker": ticker,
                        "price": round(curr, 2),
                        "change": chg,
                        "alert": alert
                    })
            except Exception:
                pass

    # Top movers from scan universe (quick scan)
    movers = []
    for ticker in SCAN_UNIVERSE[:30]:
        try:
            hist = yf.Ticker(ticker).history(period="5d")
            if len(hist) >= 2:
                curr = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2])
                chg = round((curr / prev - 1) * 100, 2)
                movers.append({"ticker": ticker, "price": round(curr, 2), "change": chg})
        except Exception:
            pass

    movers.sort(key=lambda x: x["change"], reverse=True)
    briefing["top_movers"]["gainers"] = movers[:5]
    briefing["top_movers"]["losers"] = movers[-5:][::-1]

    # Summary
    idx_moves = briefing["overnight_moves"]
    if idx_moves:
        avg_chg = sum(m["change"] for m in idx_moves) / len(idx_moves)
        if avg_chg > 0.5:
            mood = "Markets are green"
        elif avg_chg < -0.5:
            mood = "Markets are red"
        else:
            mood = "Markets are mixed"
        briefing["summary"] = f"{mood}. {idx_moves[0]['name']} {'+' if idx_moves[0]['change'] > 0 else ''}{idx_moves[0]['change']}%."

    return briefing


def scan_unusual_volume() -> list:
    """
    Find stocks trading at 2x+ their average volume.
    Unusual volume = institutional activity = something is happening.
    """
    results = []
    for ticker in SCAN_UNIVERSE:
        try:
            hist = yf.Ticker(ticker).history(period="1mo")
            if hist.empty or len(hist) < 10:
                continue

            avg_vol = float(hist["Volume"].iloc[:-1].tail(20).mean())
            today_vol = float(hist["Volume"].iloc[-1])
            price = float(hist["Close"].iloc[-1])
            prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else price
            chg = round((price / prev - 1) * 100, 2)

            if avg_vol > 0:
                vol_ratio = round(today_vol / avg_vol, 1)
                if vol_ratio >= 1.8:
                    results.append({
                        "ticker": ticker,
                        "price": round(price, 2),
                        "change": chg,
                        "volume": int(today_vol),
                        "avg_volume": int(avg_vol),
                        "vol_ratio": vol_ratio,
                        "signal": "ACCUMULATION" if chg > 0 else "DISTRIBUTION",
                        "note": f"{vol_ratio}x normal volume {'with price up' if chg > 0 else 'with price down'} — {'buyers' if chg > 0 else 'sellers'} are aggressive"
                    })
        except Exception:
            continue

    results.sort(key=lambda x: x["vol_ratio"], reverse=True)
    return results[:15]


def scan_breakouts() -> dict:
    """
    Find stocks near 52-week highs (momentum breakouts) or lows (reversal candidates).
    """
    near_highs = []
    near_lows = []

    for ticker in SCAN_UNIVERSE:
        try:
            hist = yf.Ticker(ticker).history(period="1y")
            if hist.empty or len(hist) < 60:
                continue

            price = float(hist["Close"].iloc[-1])
            high_52w = float(hist["High"].max())
            low_52w = float(hist["Low"].min())

            pct_from_high = round((price / high_52w - 1) * 100, 1)
            pct_from_low = round((price / low_52w - 1) * 100, 1)

            info = yf.Ticker(ticker).info
            name = info.get("shortName", ticker)

            # Within 5% of 52-week high = breakout candidate
            if pct_from_high >= -5:
                near_highs.append({
                    "ticker": ticker,
                    "name": name,
                    "price": round(price, 2),
                    "high_52w": round(high_52w, 2),
                    "pct_from_high": pct_from_high,
                    "signal": "NEW HIGH" if pct_from_high >= -1 else "NEAR HIGH",
                    "note": f"{'At' if pct_from_high >= -1 else 'Within ' + str(abs(pct_from_high)) + '% of'} 52-week high — strong momentum"
                })

            # Within 10% of 52-week low = potential reversal
            if pct_from_low <= 15:
                near_lows.append({
                    "ticker": ticker,
                    "name": name,
                    "price": round(price, 2),
                    "low_52w": round(low_52w, 2),
                    "pct_from_low": pct_from_low,
                    "signal": "NEW LOW" if pct_from_low <= 3 else "NEAR LOW",
                    "note": f"{'Near' if pct_from_low <= 3 else str(pct_from_low) + '% above'} 52-week low — potential reversal or value trap"
                })

        except Exception:
            continue

    near_highs.sort(key=lambda x: x["pct_from_high"], reverse=True)
    near_lows.sort(key=lambda x: x["pct_from_low"])

    return {
        "breakouts": near_highs[:10],
        "near_lows": near_lows[:10]
    }


def _nth_weekday_of_month(year: int, month: int, weekday: int, n: int):
    """
    Return the date of the nth occurrence of a weekday in a given month.
    weekday: 0=Monday ... 6=Sunday.  n: 1-based (1=first, 2=second, ...).
    Returns None if the nth occurrence doesn't exist.
    """
    first_day, days_in_month = cal.monthrange(year, month)
    # Find the first occurrence of the target weekday
    first_occ = 1 + (weekday - first_day) % 7
    target = first_occ + (n - 1) * 7
    if target > days_in_month:
        return None
    from datetime import date
    return date(year, month, target)


def _first_business_day_of_month(year: int, month: int):
    """Return the first business day (Mon-Fri) of the given month."""
    from datetime import date
    d = date(year, month, 1)
    while d.weekday() >= 5:  # Saturday=5, Sunday=6
        d += timedelta(days=1)
    return d


def _fetch_dynamic_calendar() -> list:
    """
    Generate upcoming economic events for the next 3 months based on
    well-known recurring release patterns.  These are approximate dates;
    the hardcoded ECONOMIC_CALENDAR takes priority for exact dates.
    """
    from datetime import date
    today = datetime.now().date()
    end_date = today + timedelta(days=92)  # ~3 months

    events = []

    # Collect months to generate events for (current + next 3)
    months = []
    d = today.replace(day=1)
    for _ in range(4):
        months.append((d.year, d.month))
        # Advance to next month
        if d.month == 12:
            d = d.replace(year=d.year + 1, month=1)
        else:
            d = d.replace(month=d.month + 1)

    for year, month in months:
        # --- Non-Farm Payrolls: first Friday of the month ---
        nfp = _nth_weekday_of_month(year, month, 4, 1)  # Friday=4
        if nfp and today <= nfp <= end_date:
            events.append({
                "date": nfp.strftime("%Y-%m-%d"),
                "event": "Non-Farm Payrolls (Jobs Report)",
                "impact": "HIGH",
                "description": "Monthly jobs data — biggest market mover of the month",
            })

        # --- ISM Manufacturing PMI: first business day of the month ---
        ism = _first_business_day_of_month(year, month)
        if ism and today <= ism <= end_date:
            events.append({
                "date": ism.strftime("%Y-%m-%d"),
                "event": "ISM Manufacturing PMI",
                "impact": "MEDIUM",
                "description": "Manufacturing activity gauge — above 50 = expansion",
            })

        # --- CPI: second week Tue/Wed (2nd Tuesday used as proxy) ---
        cpi = _nth_weekday_of_month(year, month, 1, 2)  # 2nd Tuesday
        if cpi and today <= cpi <= end_date:
            events.append({
                "date": cpi.strftime("%Y-%m-%d"),
                "event": "CPI Inflation Report",
                "impact": "HIGH",
                "description": "Consumer Price Index — key inflation gauge the Fed watches",
            })

        # --- PPI: day after CPI ---
        if cpi:
            ppi = cpi + timedelta(days=1)
            if today <= ppi <= end_date:
                events.append({
                    "date": ppi.strftime("%Y-%m-%d"),
                    "event": "PPI (Producer Prices)",
                    "impact": "MEDIUM",
                    "description": "Producer prices — leading indicator for consumer inflation",
                })

        # --- Retail Sales: mid-month (~3rd Tuesday) ---
        retail = _nth_weekday_of_month(year, month, 1, 3)  # 3rd Tuesday
        if retail and today <= retail <= end_date:
            events.append({
                "date": retail.strftime("%Y-%m-%d"),
                "event": "Retail Sales",
                "impact": "MEDIUM",
                "description": "Consumer spending strength — 70% of GDP is consumption",
            })

        # --- JOLTS: first Tuesday of the month ---
        jolts = _nth_weekday_of_month(year, month, 1, 1)  # 1st Tuesday
        if jolts and today <= jolts <= end_date:
            events.append({
                "date": jolts.strftime("%Y-%m-%d"),
                "event": "JOLTS Job Openings",
                "impact": "MEDIUM",
                "description": "Labor market demand — falling openings signal cooling",
            })

    # --- GDP: released quarterly (advance estimate ~last week of month after quarter ends) ---
    # Q1->late April, Q2->late July, Q3->late October, Q4->late January
    gdp_release = {1: 4, 2: 7, 3: 10, 4: 1}
    for quarter, release_month in gdp_release.items():
        release_year = year if release_month >= today.month else today.year
        # Also handle January release belonging to next year's calendar
        if quarter == 4 and release_month == 1:
            release_year = today.year if today.month <= 1 else today.year + 1
        else:
            release_year = today.year if release_month >= today.month else today.year + 1
        # Last Thursday of the release month as proxy
        gdp_date = _nth_weekday_of_month(release_year, release_month, 3, 4)  # 4th Thursday
        if gdp_date and today <= gdp_date <= end_date:
            q_label = f"Q{quarter}"
            events.append({
                "date": gdp_date.strftime("%Y-%m-%d"),
                "event": f"GDP ({q_label} Advance)",
                "impact": "HIGH",
                "description": f"First estimate of {q_label} GDP growth — recession vs expansion",
            })

    # --- FOMC: ~8 meetings per year, roughly every 6-7 weeks ---
    # Generate approximate FOMC dates: 2nd or 3rd Wednesday of
    # Jan, Mar, May, Jun, Jul, Sep, Nov, Dec
    fomc_months = [1, 3, 5, 6, 7, 9, 11, 12]
    for fm in fomc_months:
        for yr in [today.year, today.year + 1]:
            # FOMC typically meets the 2nd or 3rd week; use 3rd Wednesday
            fomc_date = _nth_weekday_of_month(yr, fm, 2, 3)  # 3rd Wednesday
            if fomc_date and today <= fomc_date <= end_date:
                events.append({
                    "date": fomc_date.strftime("%Y-%m-%d"),
                    "event": "FOMC Rate Decision",
                    "impact": "HIGH",
                    "description": "Federal Reserve interest rate decision and press conference",
                })

    return events


def get_economic_calendar() -> list:
    """Return upcoming economic events (dynamic + hardcoded fallback)."""
    today = datetime.now().date()

    # Build a dict of hardcoded events keyed by date for priority lookup
    hardcoded_by_date = {}
    for event in ECONOMIC_CALENDAR:
        event_date = datetime.strptime(event["date"], "%Y-%m-%d").date()
        if event_date >= today:
            hardcoded_by_date.setdefault(event["date"], []).append(event)

    # Generate dynamic events
    dynamic_events = _fetch_dynamic_calendar()

    # Merge: hardcoded events take priority for the same date+event name
    hardcoded_keys = set()
    for date_str, evts in hardcoded_by_date.items():
        for e in evts:
            hardcoded_keys.add((date_str, e["event"]))

    merged = []

    # Add all hardcoded events first
    for date_str, evts in hardcoded_by_date.items():
        for e in evts:
            merged.append(e)

    # Add dynamic events only if no hardcoded event exists for same date+name
    for e in dynamic_events:
        key = (e["date"], e["event"])
        if key not in hardcoded_keys:
            event_date = datetime.strptime(e["date"], "%Y-%m-%d").date()
            if event_date >= today:
                merged.append(e)

    # Sort by date and add urgency / days_until
    upcoming = []
    for event in merged:
        event_date = datetime.strptime(event["date"], "%Y-%m-%d").date()
        days_until = (event_date - today).days
        upcoming.append({
            **event,
            "days_until": days_until,
            "urgency": "TODAY" if days_until == 0 else "TOMORROW" if days_until == 1 else "THIS WEEK" if days_until <= 5 else "UPCOMING"
        })

    upcoming.sort(key=lambda x: x["days_until"])
    return upcoming[:15]


def _get_market_status():
    now = datetime.now()
    hour = now.hour
    minute = now.minute
    weekday = now.weekday()

    if weekday >= 5:
        return "CLOSED (Weekend)"
    elif hour < 9 or (hour == 9 and minute < 30):
        return "PRE-MARKET"
    elif hour < 16:
        return "OPEN"
    else:
        return "AFTER-HOURS"
