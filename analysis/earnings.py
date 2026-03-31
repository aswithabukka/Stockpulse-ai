"""
Earnings Calendar Engine
Never get blindsided by an earnings report again.
Shows upcoming earnings, historical beats/misses, and proximity warnings.
"""

import yfinance as yf
from datetime import datetime, timedelta


def get_earnings_info(ticker: str) -> dict:
    """Get earnings calendar and history for a stock."""
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        result = {
            "available": True,
            "ticker": ticker,
            "next_earnings": None,
            "days_until_earnings": None,
            "earnings_proximity_warning": None,
            "history": [],
            "summary": ""
        }

        # Next earnings date
        try:
            cal = stock.calendar
            if cal is not None:
                if isinstance(cal, dict):
                    earnings_date = cal.get("Earnings Date")
                    if earnings_date:
                        if isinstance(earnings_date, list) and len(earnings_date) > 0:
                            next_date = earnings_date[0]
                        else:
                            next_date = earnings_date

                        if hasattr(next_date, 'strftime'):
                            result["next_earnings"] = next_date.strftime("%Y-%m-%d")
                            days_until = (next_date - datetime.now()).days
                            if hasattr(next_date, 'date'):
                                days_until = (next_date.date() - datetime.now().date()).days
                            result["days_until_earnings"] = max(0, days_until)

                            # Proximity warning
                            if 0 <= days_until <= 3:
                                result["earnings_proximity_warning"] = "IMMINENT"
                            elif days_until <= 7:
                                result["earnings_proximity_warning"] = "THIS WEEK"
                            elif days_until <= 14:
                                result["earnings_proximity_warning"] = "WITHIN 2 WEEKS"
                            elif days_until <= 30:
                                result["earnings_proximity_warning"] = "THIS MONTH"
        except Exception:
            pass

        # Earnings history (beat/miss)
        try:
            earnings_hist = stock.earnings_dates
            if earnings_hist is not None and not earnings_hist.empty:
                # Get last 4 quarters of actual results
                past = earnings_hist[earnings_hist.index <= datetime.now()].head(8)

                beats = 0
                misses = 0
                total = 0

                for idx, row in past.iterrows():
                    estimate = row.get("EPS Estimate")
                    actual = row.get("Reported EPS")
                    surprise = row.get("Surprise(%)")

                    if actual is not None and estimate is not None:
                        try:
                            actual_val = float(actual)
                            estimate_val = float(estimate)
                            surprise_val = float(surprise) if surprise is not None else None

                            if actual_val > estimate_val:
                                verdict = "BEAT"
                                beats += 1
                            elif actual_val < estimate_val:
                                verdict = "MISS"
                                misses += 1
                            else:
                                verdict = "MET"

                            total += 1
                            result["history"].append({
                                "date": idx.strftime("%Y-%m-%d") if hasattr(idx, 'strftime') else str(idx),
                                "estimate": round(estimate_val, 2),
                                "actual": round(actual_val, 2),
                                "surprise_pct": round(surprise_val, 2) if surprise_val is not None else None,
                                "verdict": verdict
                            })
                        except (ValueError, TypeError):
                            continue

                result["history"] = result["history"][:4]  # Last 4 quarters

                if total > 0:
                    result["beat_rate"] = round(beats / total * 100, 0)
                    result["beat_count"] = beats
                    result["miss_count"] = misses
                    result["total_reported"] = total
        except Exception:
            pass

        # Build summary
        parts = []
        if result["next_earnings"]:
            days = result["days_until_earnings"]
            parts.append(f"Next earnings: {result['next_earnings']} ({days} days away).")
            if result["earnings_proximity_warning"] in ("IMMINENT", "THIS WEEK"):
                parts.append("WARNING: Earnings imminent — expect elevated volatility and wider spreads.")
        else:
            parts.append("Next earnings date not available.")

        if result.get("beat_rate") is not None:
            parts.append(f"Beat rate: {result['beat_rate']:.0f}% over last {result['total_reported']} quarters.")

        result["summary"] = " ".join(parts)
        return result

    except Exception as e:
        return {
            "available": False,
            "summary": f"Earnings data unavailable: {str(e)}"
        }
