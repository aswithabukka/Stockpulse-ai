# StockPulse — AI-Powered Stock Analysis & Recommendation Engine

<div align="center">

![Python](https://img.shields.io/badge/Python-3.x-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?style=for-the-badge&logo=chartdotjs&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Portfolio-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)

**A comprehensive, multi-factor stock analysis platform combining technical, fundamental, sentiment, macro, options, and risk analysis with market regime awareness — all powered by free data sources.**

[Features](#features) · [Screenshots](#screenshots) · [Installation](#installation) · [API Reference](#api-reference) · [Architecture](#architecture) · [Tech Stack](#tech-stack)

</div>

---

## What is StockPulse?

StockPulse is a self-hosted stock analysis tool built for traders and investors who want institutional-grade analytics without expensive data subscriptions. It pulls real-time data from Yahoo Finance, performs multi-factor analysis across 12+ dimensions, and delivers actionable buy/sell recommendations with regime-adjusted confidence scores.

Unlike simple stock screeners, StockPulse understands *market context* — it detects whether you're in a bull, bear, or sideways market and adjusts its recommendations accordingly. It combines technical signals, fundamental valuations, news sentiment, macroeconomic conditions, and risk metrics into a single composite score.

### Key Highlights

- **12+ Analysis Modules** — Technical indicators, fundamental metrics, news sentiment, macro analysis, options chains, Fibonacci levels, earnings tracking, risk profiling, and more
- **Market Regime Awareness** — Automatically detects bull/bear/sideways conditions and adjusts signal weights
- **Portfolio Tracker** — SQLite-backed portfolio management with P&L tracking, allocation analysis, and correlation matrix
- **Backtesting Engine** — Test how recommendation signals would have performed historically
- **Options Analysis** — Implied volatility, put/call ratios, max pain calculations, unusual activity detection
- **Real-Time Streaming** — Server-Sent Events for live price updates on your watchlist
- **Smart Scanners** — Unusual volume detection, 52-week breakout candidates, budget-aware stock picker
- **Zero Cost** — All data from Yahoo Finance and Google News RSS. No API keys needed.

---

## Features

### Dashboard & Market Intelligence

| Feature | Description |
|---------|-------------|
| **Morning Briefing** | Daily summary of overnight index moves, top gainers/losers, and watchlist alerts |
| **Fear & Greed Gauge** | Composite sentiment indicator (0-100) derived from VIX, momentum, safe haven demand, and risk appetite |
| **Market Regime Detection** | Analyzes SPY across 5 signals to classify market as BULL, BEAR, or SIDEWAYS |
| **Economic Calendar** | Dynamically generated upcoming events (FOMC, CPI, NFP, GDP) based on recurring patterns |
| **Live Macro Factors** | Real-time VIX, treasury yields, dollar strength, gold, oil, and crypto with impact analysis |

### Stock Analysis (per ticker)

| Module | What It Analyzes |
|--------|-----------------|
| **Technical** | RSI, MACD, Bollinger Bands, SMA (20/50/200), EMA, Stochastic, ATR, OBV, ADX, VWAP, MFI, gap detection |
| **Fundamental** | P/E, Forward P/E, P/B, PEG, profit margins, ROE, revenue/earnings growth, debt ratios, dividend sustainability |
| **Sentiment** | VADER NLP with 50+ financial-specific term enhancements on Google News RSS and Yahoo Finance headlines |
| **Macro Impact** | How current macro conditions (rates, VIX, dollar, commodities) specifically affect this stock's sector |
| **Risk Profile** | Sharpe, Sortino, Calmar ratios, max drawdown, VaR (95%/99%), CVaR, beta, alpha, win rate, profit factor |
| **Options** | Implied volatility, ATM IV, put/call ratio (volume & OI), max pain, IV term structure, unusual activity |
| **Fibonacci** | Retracement levels (23.6% to 78.6%), extensions (127.2% to 261.8%), current zone significance |
| **Earnings** | Next earnings date, proximity warnings, historical beat/miss rate, EPS surprise history |
| **Recommendation** | Composite score (-10 to +10) with regime-adjusted weights, price targets, stop loss, timing advice |

### Portfolio & Alerts

| Feature | Description |
|---------|-------------|
| **Portfolio Tracker** | Add/remove holdings with cost basis, track real-time P&L, allocation percentages |
| **Correlation Matrix** | Calculate cross-holding correlations with diversification score (0-100) |
| **Price Alerts** | Set alerts for price above/below, % change, or volume spikes — checked every 60s in background |
| **Notification System** | In-app toast notifications when alerts trigger |

### Scanners & Tools

| Feature | Description |
|---------|-------------|
| **Quick Scanner** | Scan 15+ major stocks ranked by composite score |
| **Budget Picker** | Find best stocks within a price range — shows shares buyable, estimated profit/loss, risk:reward ratio |
| **Unusual Volume** | Detect stocks trading at 2x+ average volume (institutional activity) |
| **Breakout Watch** | Stocks near 52-week highs (momentum) or lows (reversal candidates) |
| **Market Heatmap** | Visual snapshot of 60 stocks across 7 sectors, color-coded by daily change |
| **Sector Rotation** | 11 sector ETFs ranked by 1W/1M/3M performance with volume trends |
| **Stock Compare** | Side-by-side comparison of up to 5 stocks across all metrics |
| **Backtesting** | Test signal-based or composite strategies with equity curve, trade log, and performance metrics |

### Export & Streaming

| Feature | Description |
|---------|-------------|
| **CSV Export** | Download 1-year OHLCV price data for any ticker |
| **JSON Report** | Download full analysis report with recommendation, technicals, fundamentals, risk metrics |
| **SSE Price Stream** | Real-time price updates via Server-Sent Events (15-second intervals) |

### UI/UX

| Feature | Description |
|---------|-------------|
| **Dark/Light Theme** | Toggle between dark and light mode, persisted in localStorage |
| **Mobile Responsive** | 3 breakpoints (480px, 768px, 1024px) with horizontal scroll tables |
| **10-Tab SPA** | Dashboard, Portfolio, Budget Picks, Scanner, Heatmap, Sectors, Compare, Watchlist, Alerts, Settings |
| **Interactive Charts** | Price with SMA overlays, RSI with zones, MACD histogram, MFI, drawdown, backtest equity curve |

---

## Screenshots

> Run the app locally and navigate to `http://localhost:5050` to see the full UI.

**Dashboard** — Morning briefing, Fear & Greed gauge, market regime banner, macro indicators, economic calendar

**Stock Analysis** — Full analysis with price chart, RSI, MACD, MFI, drawdown chart, risk metrics, Fibonacci levels, sentiment breakdown, price targets

**Portfolio** — Holdings table with real-time P&L, allocation bars, correlation matrix

**Heatmap** — Sector-grouped stocks color-coded by daily performance

---

## Installation

### Prerequisites

- Python 3.9+
- pip

### Setup

```bash
# Clone the repository
git clone https://github.com/aswithabukka/Stockpulse-ai.git
cd Stockpulse-ai

# Install dependencies
pip install -r requirements.txt

# Download NLTK data (first time only)
python -c "import nltk; nltk.download('vader_lexicon')"

# Run the application
python app.py
```

The app will start on **http://localhost:5050**. On first visit, you'll be prompted to set a passcode (minimum 6 characters).

### Production Deployment

```bash
FLASK_ENV=production python app.py
# Runs with debug=False on 0.0.0.0:5050
```

For production, also consider:
- Setting `force_https=True` and `session_cookie_secure=True` in Talisman config
- Using Redis for rate limiting instead of memory store
- Running behind a reverse proxy (nginx/gunicorn)

---

## Running Tests

```bash
# Run the full test suite (95 tests)
pytest tests/ -v

# Run specific test categories
pytest tests/test_analysis.py -k "TestTTLCache" -v
pytest tests/test_analysis.py -k "TestSanitizeTicker" -v
pytest tests/test_analysis.py -k "TestPortfolioDB" -v
```

The test suite covers:
- Cache operations (TTL expiration, cleanup, stats)
- Technical indicator computation and signal generation
- Fundamental analysis with various P/E scenarios
- Input sanitization (SQL injection, XSS prevention)
- Portfolio database CRUD operations
- Options calculations (max pain, ATM IV)
- Economic calendar and market status

All tests use mock data — no external API calls.

---

## API Reference

### Authentication

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/login` | GET | Login page |
| `/auth/setup` | POST | First-time passcode setup |
| `/auth/login` | POST | Authenticate with passcode |
| `/auth/logout` | GET | Clear session |
| `/auth/change-passcode` | POST | Change passcode (requires old passcode) |

### Analysis Endpoints

All endpoints require an authenticated session.

```bash
# Full stock analysis
GET /api/analyze/AAPL

# Quick scan (default watchlist or custom)
GET /api/quick-scan?tickers=AAPL,MSFT,GOOGL

# Options analysis
GET /api/options/AAPL

# Backtest
GET /api/backtest/AAPL?period=2y&capital=10000&strategy=signals

# Market overview
GET /api/market-overview

# Compare stocks
GET /api/compare?tickers=AAPL,MSFT,GOOGL

# Budget scanner
GET /api/budget-scan?min_price=10&max_price=50&budget=1000

# Sector performance
GET /api/trending-sectors

# Market heatmap
GET /api/heatmap

# Fear & Greed index
GET /api/fear-greed

# Unusual volume scan
GET /api/unusual-volume

# Breakout candidates
GET /api/breakouts

# Economic calendar
GET /api/economic-calendar

# Morning briefing
GET /api/morning-briefing?watchlist=AAPL,MSFT
```

### Portfolio Endpoints

```bash
# Get portfolio
GET /api/portfolio

# Add holding
POST /api/portfolio/add
Body: {"ticker": "AAPL", "shares": 10, "cost_basis": 150.00, "purchase_date": "2024-01-15"}

# Remove holding
POST /api/portfolio/remove
Body: {"id": 1}

# Update holding
POST /api/portfolio/update
Body: {"id": 1, "shares": 15, "notes": "Added more"}

# Correlation matrix
GET /api/portfolio/correlation
```

### Alert Endpoints

```bash
# List alerts
GET /api/alerts

# Create alert
POST /api/alerts/add
Body: {"ticker": "AAPL", "alert_type": "price_above", "target_value": 200, "condition": "above"}

# Delete alert
POST /api/alerts/delete
Body: {"id": 1}

# Check alerts (manual trigger)
GET /api/alerts/check

# Reset triggered alert
POST /api/alerts/reset
Body: {"id": 1}
```

### Export & Streaming

```bash
# Download CSV
GET /api/export/csv/AAPL

# Download JSON report
GET /api/export/report/AAPL

# SSE price stream (connect with EventSource)
GET /api/stream/prices?tickers=AAPL,MSFT,GOOGL

# Cache stats
GET /api/cache/stats

# Clear cache
POST /api/cache/clear
```

---

## Architecture

### System Overview

```
┌──────────────┐     ┌──────────────┐     ┌──────────────────────────────────┐
│   Browser    │────>│  Flask App   │────>│  Yahoo Finance (yfinance)        │
│  (Chart.js)  │<────│  (port 5050) │<────│  Google News RSS                 │
│              │ SSE │              │     └──────────────────────────────────┘
└──────────────┘     │  ┌────────┐  │
                     │  │ Cache  │  │     ┌──────────────────────────────────┐
                     │  │ Layer  │  │     │  SQLite (portfolio.db)           │
                     │  └────────┘  │────>│  - Holdings table               │
                     │              │<────│  - Alerts table                  │
                     └──────────────┘     └──────────────────────────────────┘
```

### Request Flow

```
User Search ──> Ticker Validation ──> Cache Check ──> yfinance (with retry)
                                                          │
                ┌─────────────────────────────────────────┘
                │ ThreadPoolExecutor (8 workers)
                ├── Technical Analysis
                ├── Fundamental Analysis
                ├── Sentiment Analysis
                ├── Macro Analysis
                ├── Risk Metrics
                ├── Fibonacci Levels
                ├── Earnings Info
                └── Gap Detection
                         │
                         v
                Recommendation Engine
                ├── Detect Market Regime (BULL/BEAR/SIDEWAYS)
                ├── Apply Regime-Adjusted Weights
                ├── Calculate Composite Score (-10 to +10)
                ├── Generate Price Targets & Stop Loss
                └── Create Timing Advice
                         │
                         v
                JSON Response ──> Frontend Rendering
```

### Caching Strategy

| Cache Instance | TTL | Contents |
|---------------|-----|----------|
| `price_cache` | 2 min | Stock price history (OHLCV) |
| `info_cache` | 10 min | Company info (sector, P/E, market cap) |
| `analysis_cache` | 5 min | Computed analysis results |
| `macro_cache` | 3 min | Market indicators (VIX, yields, etc.) |

### Analysis Module Pipeline

Each analysis module returns a standardized dict:
```python
{
    "signal": "STRONG BUY" | "BUY" | "HOLD" | "SELL" | "STRONG SELL",
    "score": float,       # Normalized score
    "details": [...],     # Module-specific details
    "summary": str        # Human-readable summary
}
```

The recommendation engine combines these with regime-adjusted weights:

| Regime | Technical | Fundamental | Sentiment | Macro |
|--------|-----------|-------------|-----------|-------|
| BULL | 30% | 30% | 20% | 20% |
| BEAR | 25% | 25% | 20% | 30% |
| SIDEWAYS | 30% | 30% | 20% | 20% |

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Web Framework** | Flask 3.1.0 | API server, routing, sessions |
| **Data Provider** | yfinance | Stock prices, company info, options chains |
| **DataFrames** | pandas, numpy | Data manipulation and computation |
| **Technical Indicators** | pandas-ta | RSI, MACD, Bollinger, ATR, OBV, etc. |
| **NLP** | NLTK (VADER), TextBlob | News sentiment analysis |
| **Database** | SQLite | Portfolio holdings, price alerts |
| **Caching** | Custom TTLCache | In-memory cache with per-key TTL |
| **Retry Logic** | tenacity | Automatic retry with exponential backoff |
| **Parallelism** | ThreadPoolExecutor | Concurrent yfinance API calls |
| **Auth** | bcrypt | Passcode hashing (12 rounds) |
| **Rate Limiting** | flask-limiter | Brute-force protection |
| **CSRF** | flask-wtf | Form protection |
| **Security Headers** | flask-talisman | CSP, HSTS, X-Frame-Options |
| **Charts** | Chart.js 4.4 | Price, RSI, MACD, MFI, drawdown, equity curve |
| **Testing** | pytest | 95 unit tests with mock data |
| **Frontend** | Vanilla JS, CSS3 | No framework dependencies |

---

## Security

- **Passcode Authentication** — bcrypt-hashed (12 rounds), stored in `.credentials.json` with `0o600` permissions
- **Session Management** — HTTP-only cookies, SameSite=Lax, 60-minute inactivity timeout
- **Brute-Force Protection** — 5 failed attempts triggers 15-minute lockout, rate limited to 10/min
- **CSRF Protection** — flask-wtf tokens on all form submissions
- **Security Headers** — Content-Security-Policy, X-Frame-Options DENY, X-Content-Type-Options nosniff
- **Input Sanitization** — `sanitize_ticker()` strips all non-alphanumeric characters, max 10 chars
- **Rate Limiting** — 200 requests/min default, 10/min login, 5/min passcode change

---

## Project Structure

```
stock-advisor/
├── app.py                       # Flask app (30+ routes, SSE streaming, parallel execution)
├── cache.py                     # TTL-based in-memory cache system
├── security.py                  # Auth, session management, input sanitization
├── requirements.txt             # Python dependencies
├── analysis/
│   ├── technical.py             # 12+ technical indicators & signal generation
│   ├── fundamental.py           # 15+ fundamental metrics & valuation scoring
│   ├── sentiment.py             # VADER NLP with financial lexicon enhancements
│   ├── macro.py                 # 7+ live macro indicators with sector impact analysis
│   ├── recommender.py           # Composite scoring engine with regime detection
│   ├── risk.py                  # 12+ risk metrics (Sharpe, VaR, drawdown, beta, alpha)
│   ├── levels.py                # Fibonacci retracements & pivot points
│   ├── earnings.py              # Earnings calendar & beat/miss history
│   ├── briefing.py              # Morning briefing, scanners, dynamic economic calendar
│   ├── options.py               # Options chain analysis (IV, P/C ratio, max pain)
│   ├── backtest.py              # Backtesting engine (signal & composite strategies)
│   └── portfolio_db.py          # SQLite portfolio tracker & alert system
├── templates/
│   ├── index.html               # Multi-tab SPA (10 views)
│   └── login.html               # Authentication UI
├── static/
│   ├── css/style.css            # Dark/Light theme, responsive design
│   └── js/app.js                # Frontend logic (1300+ lines)
└── tests/
    ├── conftest.py              # Shared fixtures & mock data generators
    └── test_analysis.py         # 95 tests across 7 modules
```

---

## Contributing

Contributions are welcome. Please open an issue to discuss proposed changes before submitting a PR.

---

## Disclaimer

StockPulse is for **educational and informational purposes only**. It does NOT constitute financial advice. Always consult a qualified financial advisor before making investment decisions. Past performance does not guarantee future results.

---

## License

MIT License. See [LICENSE](LICENSE) for details.
