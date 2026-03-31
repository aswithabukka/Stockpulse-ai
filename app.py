"""
StockPulse — AI-Powered Stock Analysis & Recommendation Engine
Flask backend serving technical, fundamental, sentiment, macro,
risk, options, backtesting, portfolio tracking, and Fibonacci analysis
with market regime awareness.

Security: Passcode-based authentication, bcrypt hashing, CSRF protection,
rate limiting, secure headers, session timeout.
"""

import os
import io
import csv
import json
import secrets
import logging
import threading
import time
import traceback
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from flask import (
    Flask, render_template, jsonify, request, session,
    redirect, url_for, Response, stream_with_context
)
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman
import yfinance as yf
import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from analysis.technical import compute_indicators, generate_signals, get_support_resistance, detect_gaps
from analysis.fundamental import analyze_fundamentals
from analysis.sentiment import analyze_news_sentiment
from analysis.macro import get_macro_analysis, get_market_indicators, calculate_fear_greed
from analysis.recommender import generate_recommendation, get_top_picks, detect_market_regime
from analysis.risk import calculate_risk_metrics
from analysis.levels import calculate_fibonacci_levels, calculate_pivot_points
from analysis.earnings import get_earnings_info
from analysis.options import analyze_options
from analysis.backtest import run_backtest
from analysis.portfolio_db import (
    add_holding, remove_holding, update_holding, get_portfolio,
    get_portfolio_correlation, add_alert, get_alerts, delete_alert,
    check_alerts, reset_alert
)
from analysis.briefing import (
    generate_morning_briefing, scan_unusual_volume,
    scan_breakouts, get_economic_calendar
)
from security import (
    is_setup_complete, setup_passcode, verify_passcode,
    change_passcode, login_required, sanitize_ticker
)
from cache import (
    cached_history, cached_info, price_cache, info_cache,
    analysis_cache, macro_cache, get_all_cache_stats
)

# ==================== LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("stockpulse.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("stockpulse")

# ==================== RETRY LOGIC ====================
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((ConnectionError, TimeoutError)),
    reraise=True
)
def fetch_with_retry(ticker_symbol, period="1y"):
    """Fetch stock history with automatic retry on network errors."""
    return cached_history(ticker_symbol, period)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((ConnectionError, TimeoutError)),
    reraise=True
)
def fetch_info_with_retry(ticker_symbol):
    """Fetch stock info with automatic retry."""
    return cached_info(ticker_symbol)


# ==================== PARALLEL FETCHING ====================
executor = ThreadPoolExecutor(max_workers=8)


def parallel_fetch(tickers, period="6mo"):
    """Fetch multiple stocks in parallel. Returns dict of ticker -> (hist, info)."""
    results = {}

    def fetch_one(ticker):
        try:
            hist = fetch_with_retry(ticker, period)
            info = fetch_info_with_retry(ticker)
            return ticker, hist, info
        except Exception as e:
            logger.warning(f"Failed to fetch {ticker}: {e}")
            return ticker, None, None

    futures = {executor.submit(fetch_one, t): t for t in tickers}
    for future in as_completed(futures):
        try:
            ticker, hist, info = future.result(timeout=30)
            if hist is not None and not hist.empty:
                results[ticker] = (hist, info)
        except Exception as e:
            logger.warning(f"Parallel fetch error: {e}")

    return results


app = Flask(__name__)

# --- Security Configuration ---
SECRET_KEY_FILE = os.path.join(os.path.dirname(__file__), ".secret_key")
if os.path.exists(SECRET_KEY_FILE):
    with open(SECRET_KEY_FILE, "r") as f:
        app.secret_key = f.read().strip()
else:
    key = secrets.token_hex(32)
    with open(SECRET_KEY_FILE, "w") as f:
        f.write(key)
    os.chmod(SECRET_KEY_FILE, 0o600)
    app.secret_key = key

# Session config
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = 3600
app.config["WTF_CSRF_TIME_LIMIT"] = 3600

# CSRF Protection
csrf = CSRFProtect(app)

# Rate Limiting
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per minute"],
    storage_uri="memory://"
)

# Security Headers
csp = {
    "default-src": "'self'",
    "script-src": ["'self'", "'unsafe-inline'", "cdn.jsdelivr.net"],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:"],
    "connect-src": "'self'",
    "font-src": "'self'",
    "frame-ancestors": "'none'",
}
Talisman(
    app,
    force_https=False,
    content_security_policy=csp,
    session_cookie_secure=False,
    frame_options="DENY",
)

# CSRF exemptions for API routes
csrf.exempt("analyze_stock")
csrf.exempt("quick_scan")
csrf.exempt("market_overview")
csrf.exempt("compare_stocks")
csrf.exempt("trending_sectors")
csrf.exempt("market_heatmap")
csrf.exempt("watchlist_scan")
csrf.exempt("budget_scan")
csrf.exempt("morning_briefing")
csrf.exempt("fear_greed")
csrf.exempt("unusual_volume")
csrf.exempt("breakouts")
csrf.exempt("economic_calendar")
csrf.exempt("options_analysis")
csrf.exempt("backtest")
csrf.exempt("portfolio_api")
csrf.exempt("portfolio_add")
csrf.exempt("portfolio_remove")
csrf.exempt("portfolio_update")
csrf.exempt("portfolio_correlation")
csrf.exempt("alerts_api")
csrf.exempt("alerts_add")
csrf.exempt("alerts_delete")
csrf.exempt("alerts_check")
csrf.exempt("alerts_reset")
csrf.exempt("export_csv")
csrf.exempt("export_report")
csrf.exempt("price_stream")
csrf.exempt("cache_stats")

DEFAULT_WATCHLIST = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA",
    "JPM", "V", "JNJ", "UNH", "XOM", "PG", "HD",
    "MA", "BAC", "ABBV", "CRM", "AMD", "NFLX",
    "COST", "LLY", "AVGO", "ORCL", "KO"
]

BUDGET_UNIVERSE = [
    "SOFI", "PLTR", "HOOD", "SNAP", "NIO", "LCID", "RIVN", "DNA",
    "SOUN", "IONQ", "JOBY", "GRAB", "WBD", "AAL", "JBLU",
    "BBAI", "RGTI", "SMCI",
    "F", "T", "PFE", "INTC", "CSCO", "BAC", "C", "WFC", "PINS",
    "DKNG", "MARA", "COIN", "UBER", "LYFT", "RBLX", "PATH",
    "U", "AI", "MU", "DAL", "UAL", "PARA", "KMI", "ET",
    "CLF", "VALE", "GOLD", "BTG", "SWN", "TELL", "OPEN",
    "PYPL", "SQ", "ROKU", "DIS", "GM", "KO", "PEP", "ABNB",
    "AMD", "SHOP", "CRWD", "PANW", "ZS", "NET", "DDOG",
    "ENPH", "FSLR", "PLUG", "CHPT", "NKE", "SBUX", "MCD",
    "BA", "GE", "WM", "TGT", "CVS", "BMY", "GILD", "MRNA",
    "CRM", "ORCL", "ADBE", "V", "MA", "JNJ", "ABBV", "MRK",
    "XOM", "CVX", "HD", "LOW", "COST",
    "AAPL", "MSFT", "GOOGL", "META", "NVDA", "AMZN", "TSLA",
    "NFLX", "JPM", "GS", "LLY", "UNH", "AVGO",
]


# ==================== BACKGROUND ALERT CHECKER ====================
def _alert_checker_loop():
    """Background thread that checks alerts every 60 seconds."""
    while True:
        try:
            triggered = check_alerts()
            if triggered:
                logger.info(f"Alerts triggered: {[a['ticker'] for a in triggered]}")
        except Exception as e:
            logger.error(f"Alert checker error: {e}")
        time.sleep(60)

alert_thread = threading.Thread(target=_alert_checker_loop, daemon=True)
alert_thread.start()


# ==================== AUTH ROUTES ====================

@app.route("/login")
def login_page():
    if session.get("authenticated"):
        return redirect(url_for("index"))
    return render_template("login.html", setup_mode=not is_setup_complete(), error=None, success=None)


@app.route("/auth/setup", methods=["POST"])
@limiter.limit("5 per minute")
def auth_setup():
    if is_setup_complete():
        return redirect(url_for("login_page"))
    passcode = request.form.get("passcode", "")
    confirm = request.form.get("confirm_passcode", "")
    if passcode != confirm:
        return render_template("login.html", setup_mode=True, error="Passcodes do not match.", success=None)
    if len(passcode) < 6:
        return render_template("login.html", setup_mode=True, error="Passcode must be at least 6 characters.", success=None)
    if setup_passcode(passcode):
        session["authenticated"] = True
        session["last_active"] = datetime.now().isoformat()
        session.permanent = True
        return redirect(url_for("index"))
    return render_template("login.html", setup_mode=True, error="Failed to set passcode.", success=None)


@app.route("/auth/login", methods=["POST"])
@limiter.limit("10 per minute")
def auth_login():
    passcode = request.form.get("passcode", "")
    result = verify_passcode(passcode)
    if result["success"]:
        session["authenticated"] = True
        session["last_active"] = datetime.now().isoformat()
        session.permanent = True
        return redirect(url_for("index"))
    return render_template("login.html", setup_mode=False, error=result["error"], success=None)


@app.route("/auth/logout")
def auth_logout():
    session.clear()
    return redirect(url_for("login_page"))


@app.route("/auth/change-passcode", methods=["POST"])
@login_required
@limiter.limit("5 per minute")
def auth_change_passcode():
    old = request.form.get("old_passcode", "")
    new = request.form.get("new_passcode", "")
    result = change_passcode(old, new)
    return jsonify(result)


# ==================== MAIN ROUTES ====================

@app.route("/")
@login_required
def index():
    return render_template("index.html")


@app.route("/api/analyze/<ticker>")
@login_required
def analyze_stock(ticker):
    """Full analysis of a single stock."""
    try:
        ticker = sanitize_ticker(ticker)
        if not ticker:
            return jsonify({"error": "Invalid ticker"}), 400

        logger.info(f"Analyzing {ticker}")

        hist = fetch_with_retry(ticker, "1y")
        if hist.empty:
            return jsonify({"error": f"No data found for ticker '{ticker}'"}), 404

        info = fetch_info_with_retry(ticker)
        company_name = info.get("shortName", info.get("longName", ticker))

        # Run analyses in parallel
        results = {}

        def run_technical():
            h = compute_indicators(hist.copy())
            results["tech_signals"] = generate_signals(h)
            results["hist_with_indicators"] = h
            results["support_resistance"] = get_support_resistance(hist)

        def run_fundamental():
            results["fund_analysis"] = analyze_fundamentals(info)

        def run_sentiment():
            results["sent_analysis"] = analyze_news_sentiment(ticker, company_name)

        def run_macro():
            sector = info.get("sector", None)
            results["macro_analysis"] = get_macro_analysis(ticker, sector)

        def run_risk():
            results["risk_metrics"] = calculate_risk_metrics(hist, ticker)

        def run_levels():
            results["fib_levels"] = calculate_fibonacci_levels(hist)
            results["pivot_points"] = calculate_pivot_points(hist)

        def run_earnings():
            results["earnings"] = get_earnings_info(ticker)

        def run_gaps():
            results["gaps"] = detect_gaps(hist)

        tasks = [run_technical, run_fundamental, run_sentiment, run_macro, run_risk, run_levels, run_earnings, run_gaps]
        futures = [executor.submit(task) for task in tasks]
        for f in as_completed(futures):
            try:
                f.result(timeout=30)
            except Exception as e:
                logger.warning(f"Analysis task error for {ticker}: {e}")

        tech_signals = results.get("tech_signals", {"overall": "N/A", "score": 0, "signals": [], "summary": ""})
        fund_analysis = results.get("fund_analysis", {"overall": "N/A", "score": 0, "metrics": [], "summary": ""})
        sent_analysis = results.get("sent_analysis", {"overall_sentiment": "NEUTRAL", "sentiment_score": 0, "summary": ""})
        macro_analysis = results.get("macro_analysis", {"factors": [], "outlook": "N/A"})
        risk_metrics = results.get("risk_metrics", {})
        fib_levels = results.get("fib_levels", {})
        pivot_points = results.get("pivot_points", {})
        earnings = results.get("earnings", {})
        gaps = results.get("gaps", [])
        support_resistance = results.get("support_resistance", {})

        recommendation = generate_recommendation(
            ticker=ticker,
            technical=tech_signals,
            fundamental=fund_analysis,
            sentiment=sent_analysis,
            macro=macro_analysis,
            price_data=support_resistance,
            risk_metrics=risk_metrics,
            earnings_info=earnings
        )

        chart_hist = hist.tail(180)
        chart_data = {
            "dates": [d.strftime("%Y-%m-%d") for d in chart_hist.index],
            "close": [round(float(v), 2) for v in chart_hist["Close"]],
            "volume": [int(v) for v in chart_hist["Volume"]],
            "high": [round(float(v), 2) for v in chart_hist["High"]],
            "low": [round(float(v), 2) for v in chart_hist["Low"]],
            "open": [round(float(v), 2) for v in chart_hist["Open"]],
        }

        hist_ind = results.get("hist_with_indicators")
        if hist_ind is not None and "SMA_20" in hist_ind.columns:
            tail = hist_ind.tail(180)
            chart_data["sma20"] = [round(float(v), 2) if not pd.isna(v) else None for v in tail["SMA_20"]]
            chart_data["sma50"] = [round(float(v), 2) if not pd.isna(v) else None for v in tail["SMA_50"]]
            if "RSI" in tail.columns:
                chart_data["rsi"] = [round(float(v), 2) if not pd.isna(v) else None for v in tail["RSI"]]
            if "MACD_12_26_9" in tail.columns:
                chart_data["macd"] = [round(float(v), 4) if not pd.isna(v) else None for v in tail["MACD_12_26_9"]]
                chart_data["macd_signal"] = [round(float(v), 4) if not pd.isna(v) else None for v in tail["MACDs_12_26_9"]]
                chart_data["macd_hist"] = [round(float(v), 4) if not pd.isna(v) else None for v in tail["MACDh_12_26_9"]]
            if "MFI" in tail.columns:
                chart_data["mfi"] = [round(float(v), 2) if not pd.isna(v) else None for v in tail["MFI"]]

        stock_info = {
            "name": company_name,
            "ticker": ticker,
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "exchange": info.get("exchange", "N/A"),
            "currency": info.get("currency", "USD"),
            "current_price": round(float(hist["Close"].iloc[-1]), 2),
            "previous_close": info.get("previousClose"),
            "day_high": info.get("dayHigh"),
            "day_low": info.get("dayLow"),
            "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
            "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "dividend_yield": info.get("dividendYield"),
            "beta": info.get("beta"),
            "avg_volume": info.get("averageVolume"),
        }

        return jsonify({
            "stock_info": stock_info,
            "recommendation": recommendation,
            "technical": tech_signals,
            "fundamental": fund_analysis,
            "sentiment": sent_analysis,
            "macro": macro_analysis,
            "support_resistance": support_resistance,
            "chart_data": chart_data,
            "risk_metrics": risk_metrics,
            "fibonacci": fib_levels,
            "pivot_points": pivot_points,
            "earnings": earnings,
            "gaps": gaps
        })

    except Exception as e:
        logger.error(f"Error analyzing {ticker}: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/quick-scan")
@login_required
def quick_scan():
    """Scan watchlist and return top picks — now with parallel fetching."""
    try:
        tickers = request.args.get("tickers", ",".join(DEFAULT_WATCHLIST[:15]))
        ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()][:20]

        data = parallel_fetch(ticker_list, "6mo")
        results = []

        for ticker, (hist, info) in data.items():
            try:
                tech_signals = generate_signals(compute_indicators(hist.copy()))
                fund_analysis = analyze_fundamentals(info)
                sent_analysis = {"overall_sentiment": "NEUTRAL", "sentiment_score": 0, "summary": "Skipped for speed"}
                macro_analysis = get_macro_analysis(ticker, info.get("sector"))

                returns = hist["Close"].pct_change().dropna()
                vol = float(returns.std() * (252 ** 0.5) * 100)
                cum = (1 + returns).cumprod()
                max_dd = float(((cum - cum.cummax()) / cum.cummax()).min() * 100)

                sr = get_support_resistance(hist)
                rec = generate_recommendation(
                    ticker=ticker, technical=tech_signals, fundamental=fund_analysis,
                    sentiment=sent_analysis, macro=macro_analysis, price_data=sr
                )

                stock_1m = (float(hist["Close"].iloc[-1]) / float(hist["Close"].iloc[-21]) - 1) * 100 if len(hist) >= 21 else 0

                results.append({
                    "ticker": ticker,
                    "name": info.get("shortName", ticker),
                    "price": round(float(hist["Close"].iloc[-1]), 2),
                    "sector": info.get("sector", "N/A"),
                    "action": rec["action"],
                    "composite_score": rec["composite_score"],
                    "confidence": rec["confidence"],
                    "technical_signal": tech_signals["overall"],
                    "fundamental_signal": fund_analysis["overall"],
                    "advice": rec["advice"],
                    "volatility": round(vol, 1),
                    "max_drawdown": round(max_dd, 1),
                    "return_1m": round(stock_1m, 1),
                    "regime": rec.get("market_regime", {}).get("regime", "N/A")
                })
            except Exception as e:
                logger.warning(f"Error scanning {ticker}: {e}")

        results.sort(key=lambda x: x["composite_score"], reverse=True)
        return jsonify({
            "results": results,
            "scanned": len(results),
            "timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/market-overview")
@login_required
def market_overview():
    try:
        indicators = get_market_indicators()
        macro = get_macro_analysis()
        regime = detect_market_regime()
        return jsonify({
            "indicators": indicators,
            "macro_factors": macro["factors"],
            "overall_outlook": macro["outlook"],
            "market_regime": regime
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/compare")
@login_required
def compare_stocks():
    try:
        tickers = request.args.get("tickers", "AAPL,MSFT,GOOGL")
        ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()][:5]

        data = parallel_fetch(ticker_list, "6mo")
        comparisons = []

        for ticker, (hist, info) in data.items():
            try:
                tech = generate_signals(compute_indicators(hist.copy()))
                fund = analyze_fundamentals(info)
                returns = hist["Close"].pct_change().dropna()
                vol = float(returns.std() * (252 ** 0.5) * 100)
                excess_ret = float(returns.mean() * 252 - 0.045)
                sharpe = round(excess_ret / (vol / 100), 2) if vol > 0 else 0
                comparisons.append({
                    "ticker": ticker, "name": info.get("shortName", ticker),
                    "price": round(float(hist["Close"].iloc[-1]), 2),
                    "pe_ratio": info.get("trailingPE"), "market_cap": info.get("marketCap"),
                    "dividend_yield": info.get("dividendYield"), "beta": info.get("beta"),
                    "sector": info.get("sector", "N/A"), "technical_signal": tech["overall"],
                    "technical_score": tech["score"], "fundamental_signal": fund["overall"],
                    "fundamental_score": fund["score"], "revenue_growth": info.get("revenueGrowth"),
                    "profit_margin": info.get("profitMargins"), "debt_to_equity": info.get("debtToEquity"),
                    "volatility": round(vol, 1), "sharpe_ratio": sharpe,
                })
            except Exception:
                continue
        return jsonify({"comparisons": comparisons})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/trending-sectors")
@login_required
def trending_sectors():
    try:
        sector_etfs = {
            "Technology": "XLK", "Healthcare": "XLV", "Financials": "XLF",
            "Energy": "XLE", "Consumer Discretionary": "XLY", "Consumer Staples": "XLP",
            "Industrials": "XLI", "Materials": "XLB", "Utilities": "XLU",
            "Real Estate": "XLRE", "Communication": "XLC"
        }
        etf_data = parallel_fetch(list(sector_etfs.values()), "3mo")
        etf_to_sector = {v: k for k, v in sector_etfs.items()}
        sectors = []
        for etf, (hist, _) in etf_data.items():
            name = etf_to_sector.get(etf, etf)
            current = float(hist["Close"].iloc[-1])
            week_ago = float(hist["Close"].iloc[-5]) if len(hist) >= 5 else current
            month_ago = float(hist["Close"].iloc[-22]) if len(hist) >= 22 else current
            three_month_ago = float(hist["Close"].iloc[0])
            vol_5d = float(hist["Volume"].tail(5).mean())
            vol_20d = float(hist["Volume"].tail(20).mean())
            vol_trend = "RISING" if vol_5d > vol_20d * 1.2 else "FALLING" if vol_5d < vol_20d * 0.8 else "NORMAL"
            sectors.append({
                "sector": name, "etf": etf, "price": round(current, 2),
                "change_1w": round(((current - week_ago) / week_ago) * 100, 2),
                "change_1m": round(((current - month_ago) / month_ago) * 100, 2),
                "change_3m": round(((current - three_month_ago) / three_month_ago) * 100, 2),
                "volume_trend": vol_trend,
            })
        sectors.sort(key=lambda x: x["change_1m"], reverse=True)
        return jsonify({"sectors": sectors})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/heatmap")
@login_required
def market_heatmap():
    try:
        sector_stocks = {
            "Technology": ["AAPL", "MSFT", "GOOGL", "META", "NVDA", "AMD", "CRM", "ORCL", "ADBE", "AVGO"],
            "Financials": ["JPM", "BAC", "GS", "V", "MA", "BRK-B"],
            "Healthcare": ["JNJ", "UNH", "LLY", "ABBV", "PFE", "MRK"],
            "Consumer": ["AMZN", "TSLA", "HD", "COST", "NKE", "MCD"],
            "Energy": ["XOM", "CVX", "COP", "SLB"],
            "Industrial": ["BA", "CAT", "HON", "GE", "UPS"],
            "Other": ["KO", "PG", "NFLX", "DIS"]
        }
        all_tickers = [t for tickers in sector_stocks.values() for t in tickers]
        data = parallel_fetch(all_tickers, "5d")
        heatmap_data = {}
        for sector, tickers in sector_stocks.items():
            sector_data = []
            for t in tickers:
                if t not in data:
                    continue
                hist, info = data[t]
                if len(hist) < 2:
                    continue
                current = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2])
                change = ((current - prev) / prev) * 100
                sector_data.append({
                    "ticker": t, "name": info.get("shortName", t),
                    "price": round(current, 2), "change": round(change, 2),
                    "market_cap": info.get("marketCap", 0)
                })
            if sector_data:
                heatmap_data[sector] = sector_data
        return jsonify({"heatmap": heatmap_data})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/watchlist-scan")
@login_required
def watchlist_scan():
    try:
        tickers = request.args.get("tickers", "")
        if not tickers:
            return jsonify({"error": "No tickers provided"}), 400
        ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()][:20]
        data = parallel_fetch(ticker_list, "6mo")
        results = []
        for ticker, (hist, info) in data.items():
            current = float(hist["Close"].iloc[-1])
            prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else current
            change = ((current - prev) / prev) * 100
            tech = generate_signals(compute_indicators(hist.copy())) if len(hist) >= 50 else {"overall": "N/A", "score": 0}
            results.append({
                "ticker": ticker, "name": info.get("shortName", ticker),
                "price": round(current, 2), "change": round(change, 2),
                "sector": info.get("sector", "N/A"), "signal": tech["overall"], "score": tech["score"]
            })
        return jsonify({"watchlist": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/morning-briefing")
@login_required
def morning_briefing():
    try:
        watchlist_str = request.args.get("watchlist", "")
        watchlist = [t.strip().upper() for t in watchlist_str.split(",") if t.strip()] if watchlist_str else None
        briefing = generate_morning_briefing(watchlist)
        return jsonify(briefing)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/fear-greed")
@login_required
def fear_greed():
    try:
        result = calculate_fear_greed()
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/unusual-volume")
@login_required
def unusual_volume():
    try:
        results = scan_unusual_volume()
        return jsonify({"results": results, "count": len(results)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/breakouts")
@login_required
def breakouts():
    try:
        results = scan_breakouts()
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/economic-calendar")
@login_required
def economic_calendar():
    try:
        events = get_economic_calendar()
        return jsonify({"events": events})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/budget-scan")
@login_required
def budget_scan():
    try:
        min_price = float(request.args.get("min_price", 5))
        max_price = float(request.args.get("max_price", 50))
        budget = float(request.args.get("budget", 500))

        results = []
        scanned = 0
        skipped_price = 0

        for ticker in BUDGET_UNIVERSE:
            try:
                hist = fetch_with_retry(ticker, "6mo")
                if hist.empty or len(hist) < 30:
                    continue
                current_price = float(hist["Close"].iloc[-1])
                scanned += 1
                if current_price < min_price or current_price > max_price:
                    skipped_price += 1
                    continue

                info = fetch_info_with_retry(ticker)
                company_name = info.get("shortName", info.get("longName", ticker))
                hist_ind = compute_indicators(hist.copy())
                tech = generate_signals(hist_ind)
                fund = analyze_fundamentals(info)
                sector = info.get("sector", "N/A")
                macro = get_macro_analysis(ticker, sector)
                sr = get_support_resistance(hist)
                rec = generate_recommendation(
                    ticker=ticker, technical=tech, fundamental=fund,
                    sentiment={"overall_sentiment": "NEUTRAL", "sentiment_score": 0, "summary": "Skipped for speed"},
                    macro=macro, price_data=sr
                )

                returns = hist["Close"].pct_change().dropna()
                ret_1m = (current_price / float(hist["Close"].iloc[-21]) - 1) * 100 if len(hist) >= 21 else 0
                ret_3m = (current_price / float(hist["Close"].iloc[-63]) - 1) * 100 if len(hist) >= 63 else 0
                vol = float(returns.std() * (252 ** 0.5) * 100)

                shares_can_buy = int(budget // current_price)
                total_invested = round(shares_can_buy * current_price, 2)
                remaining_cash = round(budget - total_invested, 2)

                upside_target = None
                upside_pct = 0
                estimated_profit = 0
                if rec.get("price_targets") and rec["price_targets"].get("upside_target"):
                    upside_target = rec["price_targets"]["upside_target"]
                    upside_pct = ((upside_target - current_price) / current_price) * 100
                    estimated_profit = round(shares_can_buy * (upside_target - current_price), 2)

                downside_target = None
                downside_pct = 0
                estimated_loss = 0
                if rec.get("price_targets") and rec["price_targets"].get("downside_risk"):
                    downside_target = rec["price_targets"]["downside_risk"]
                    downside_pct = ((current_price - downside_target) / current_price) * 100
                    estimated_loss = round(shares_can_buy * (current_price - downside_target), 2)

                stop_loss_price = rec.get("price_targets", {}).get("stop_loss")
                stop_loss_amount = round(shares_can_buy * (current_price - stop_loss_price), 2) if stop_loss_price else None
                profit_score = rec["composite_score"] + (upside_pct * 0.1)

                results.append({
                    "ticker": ticker, "name": company_name, "sector": sector,
                    "price": round(current_price, 2), "action": rec["action"],
                    "composite_score": rec["composite_score"], "confidence": rec["confidence"],
                    "technical_signal": tech["overall"], "fundamental_signal": fund["overall"],
                    "shares_can_buy": shares_can_buy, "total_invested": total_invested,
                    "remaining_cash": remaining_cash, "upside_target": upside_target,
                    "upside_pct": round(upside_pct, 1), "estimated_profit": estimated_profit,
                    "downside_target": downside_target, "downside_pct": round(downside_pct, 1),
                    "estimated_loss": estimated_loss, "stop_loss_price": stop_loss_price,
                    "stop_loss_amount": stop_loss_amount, "return_1m": round(ret_1m, 1),
                    "return_3m": round(ret_3m, 1), "volatility": round(vol, 1),
                    "risk_reward": round(upside_pct / downside_pct, 2) if downside_pct > 0 else 0,
                    "profit_score": round(profit_score, 2)
                })
            except Exception as e:
                logger.warning(f"Budget scan error for {ticker}: {e}")

        results.sort(key=lambda x: x["profit_score"], reverse=True)
        return jsonify({
            "results": results[:15], "total_found": len(results), "total_scanned": scanned,
            "skipped_outside_range": skipped_price,
            "filters": {"min_price": min_price, "max_price": max_price, "budget": budget},
            "timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ==================== NEW ROUTES ====================

@app.route("/api/options/<ticker>")
@login_required
def options_analysis(ticker):
    """Options analysis — IV, put/call ratio, max pain, unusual activity."""
    try:
        ticker = sanitize_ticker(ticker)
        if not ticker:
            return jsonify({"error": "Invalid ticker"}), 400
        logger.info(f"Options analysis: {ticker}")
        result = analyze_options(ticker)
        return jsonify(result)
    except Exception as e:
        logger.error(f"Options error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/backtest/<ticker>")
@login_required
def backtest(ticker):
    """Run backtest on a ticker."""
    try:
        ticker = sanitize_ticker(ticker)
        if not ticker:
            return jsonify({"error": "Invalid ticker"}), 400
        period = request.args.get("period", "2y")
        capital = float(request.args.get("capital", 10000))
        strategy = request.args.get("strategy", "signals")
        logger.info(f"Backtest: {ticker}, {period}, ${capital}, {strategy}")
        result = run_backtest(ticker, period, capital, strategy)
        return jsonify(result)
    except Exception as e:
        logger.error(f"Backtest error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/portfolio")
@login_required
def portfolio_api():
    """Get portfolio holdings and summary."""
    try:
        return jsonify(get_portfolio())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/portfolio/add", methods=["POST"])
@login_required
def portfolio_add():
    """Add a holding."""
    try:
        data = request.get_json()
        ticker = sanitize_ticker(data.get("ticker", ""))
        shares = float(data.get("shares", 0))
        cost_basis = float(data.get("cost_basis", 0))
        purchase_date = data.get("purchase_date")
        notes = data.get("notes", "")
        result = add_holding(ticker, shares, cost_basis, purchase_date, notes)
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/portfolio/remove", methods=["POST"])
@login_required
def portfolio_remove():
    try:
        data = request.get_json()
        return jsonify(remove_holding(int(data.get("id", 0))))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/portfolio/update", methods=["POST"])
@login_required
def portfolio_update():
    try:
        data = request.get_json()
        return jsonify(update_holding(
            int(data.get("id", 0)),
            shares=data.get("shares"),
            cost_basis=data.get("cost_basis"),
            notes=data.get("notes")
        ))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/portfolio/correlation")
@login_required
def portfolio_correlation():
    try:
        return jsonify(get_portfolio_correlation())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== ALERTS ====================

@app.route("/api/alerts")
@login_required
def alerts_api():
    try:
        return jsonify({"alerts": get_alerts(active_only=False)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/alerts/add", methods=["POST"])
@login_required
def alerts_add():
    try:
        data = request.get_json()
        ticker = sanitize_ticker(data.get("ticker", ""))
        alert_type = data.get("alert_type", "price_above")
        target = float(data.get("target_value", 0))
        condition = data.get("condition", "above")
        message = data.get("message", "")
        return jsonify(add_alert(ticker, alert_type, target, condition, message))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/alerts/delete", methods=["POST"])
@login_required
def alerts_delete():
    try:
        data = request.get_json()
        return jsonify(delete_alert(int(data.get("id", 0))))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/alerts/check")
@login_required
def alerts_check():
    try:
        triggered = check_alerts()
        return jsonify({"triggered": triggered, "count": len(triggered)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/alerts/reset", methods=["POST"])
@login_required
def alerts_reset():
    try:
        data = request.get_json()
        return jsonify(reset_alert(int(data.get("id", 0))))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ==================== EXPORT ====================

@app.route("/api/export/csv/<ticker>")
@login_required
def export_csv(ticker):
    """Export stock analysis as CSV."""
    try:
        ticker = sanitize_ticker(ticker)
        if not ticker:
            return jsonify({"error": "Invalid ticker"}), 400

        hist = fetch_with_retry(ticker, "1y")
        if hist.empty:
            return jsonify({"error": "No data"}), 404

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Date", "Open", "High", "Low", "Close", "Volume"])
        for date, row in hist.iterrows():
            writer.writerow([
                date.strftime("%Y-%m-%d"),
                round(float(row["Open"]), 2),
                round(float(row["High"]), 2),
                round(float(row["Low"]), 2),
                round(float(row["Close"]), 2),
                int(row["Volume"])
            ])

        output.seek(0)
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={ticker}_data.csv"}
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/export/report/<ticker>")
@login_required
def export_report(ticker):
    """Export full analysis report as JSON (can be converted to PDF client-side)."""
    try:
        ticker = sanitize_ticker(ticker)
        if not ticker:
            return jsonify({"error": "Invalid ticker"}), 400

        hist = fetch_with_retry(ticker, "1y")
        if hist.empty:
            return jsonify({"error": "No data"}), 404

        info = fetch_info_with_retry(ticker)
        company_name = info.get("shortName", info.get("longName", ticker))
        hist_ind = compute_indicators(hist.copy())
        tech = generate_signals(hist_ind)
        fund = analyze_fundamentals(info)
        risk = calculate_risk_metrics(hist, ticker)
        fib = calculate_fibonacci_levels(hist)
        earnings = get_earnings_info(ticker)
        sr = get_support_resistance(hist)
        rec = generate_recommendation(
            ticker=ticker, technical=tech, fundamental=fund,
            sentiment={"overall_sentiment": "NEUTRAL", "sentiment_score": 0, "summary": ""},
            macro=get_macro_analysis(ticker, info.get("sector")), price_data=sr,
            risk_metrics=risk, earnings_info=earnings
        )

        report = {
            "report_type": "StockPulse Analysis Report",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ticker": ticker,
            "company": company_name,
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "current_price": round(float(hist["Close"].iloc[-1]), 2),
            "recommendation": {
                "action": rec["action"],
                "composite_score": rec["composite_score"],
                "confidence": rec["confidence"],
                "advice": rec["advice"],
            },
            "technical_summary": {"signal": tech["overall"], "score": tech["score"], "summary": tech["summary"]},
            "fundamental_summary": {"signal": fund["overall"], "score": fund["score"], "summary": fund["summary"]},
            "risk_summary": {
                "sharpe": risk.get("sharpe_ratio"),
                "max_drawdown": risk.get("max_drawdown"),
                "volatility": risk.get("annualized_volatility"),
                "var_95": risk.get("var_95"),
            },
            "price_targets": rec.get("price_targets", {}),
            "risk_factors": rec.get("risk_factors", []),
        }

        return Response(
            json.dumps(report, indent=2),
            mimetype="application/json",
            headers={"Content-Disposition": f"attachment; filename={ticker}_report.json"}
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== REAL-TIME PRICE STREAM (SSE) ====================

@app.route("/api/stream/prices")
@login_required
def price_stream():
    """Server-Sent Events stream for real-time price updates."""
    tickers_param = request.args.get("tickers", "AAPL,MSFT,GOOGL")
    ticker_list = [t.strip().upper() for t in tickers_param.split(",") if t.strip()][:10]

    def generate():
        while True:
            try:
                updates = []
                for t in ticker_list:
                    try:
                        hist = yf.Ticker(t).history(period="1d", interval="1m")
                        if not hist.empty:
                            price = round(float(hist["Close"].iloc[-1]), 2)
                            vol = int(hist["Volume"].sum())
                            prev_close = float(hist["Open"].iloc[0])
                            change = round((price - prev_close) / prev_close * 100, 2)
                            updates.append({
                                "ticker": t, "price": price,
                                "change": change, "volume": vol
                            })
                    except Exception:
                        continue

                if updates:
                    yield f"data: {json.dumps(updates)}\n\n"
            except GeneratorExit:
                return
            except Exception as e:
                logger.error(f"SSE error: {e}")

            time.sleep(15)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


# ==================== CACHE MANAGEMENT ====================

@app.route("/api/cache/stats")
@login_required
def cache_stats():
    return jsonify(get_all_cache_stats())


@app.route("/api/cache/clear", methods=["POST"])
@login_required
def cache_clear():
    price_cache.clear()
    info_cache.clear()
    analysis_cache.clear()
    macro_cache.clear()
    return jsonify({"success": True, "message": "All caches cleared"})


# ==================== PRODUCTION CONFIG ====================

ENV = os.environ.get("FLASK_ENV", "development")

if __name__ == "__main__":
    if ENV == "production":
        logger.info("Starting StockPulse in PRODUCTION mode")
        app.run(host="0.0.0.0", port=5050, debug=False)
    else:
        logger.info("Starting StockPulse in DEVELOPMENT mode")
        app.run(debug=True, port=5050)
