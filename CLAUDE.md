# StockPulse - AI-Powered Stock Analysis & Recommendation Engine

## Project Overview

A Flask-based stock analysis tool providing technical, fundamental, sentiment, macro, risk, options, and backtesting analysis with market regime awareness. Includes a portfolio tracker, price alerts, real-time price streaming, and export capabilities. Built for traders/investors who need multi-faceted market intelligence with intelligent position sizing.

## Tech Stack

- **Backend:** Python 3.x, Flask 3.1.0
- **Data:** yfinance, pandas, pandas-ta, numpy
- **NLP:** NLTK (VADER), TextBlob
- **Security:** bcrypt, flask-limiter, flask-wtf, flask-talisman
- **Resilience:** tenacity (retry logic), ThreadPoolExecutor (parallel fetching)
- **Database:** SQLite (portfolio tracker & alerts)
- **Caching:** Custom TTL-based in-memory cache (cache.py)
- **Frontend:** HTML5, CSS3, vanilla JS, Chart.js (CDN)
- **Testing:** pytest (95 tests)
- **Config:** python-dotenv

## Project Structure

```
stock-advisor/
├── app.py                    # Main Flask app, routes, API endpoints (port 5050)
├── cache.py                  # TTL-based in-memory cache for yfinance data
├── security.py               # Auth, session management, passcode hashing
├── requirements.txt          # Python dependencies
├── stockpulse.log            # Structured application log (gitignored)
├── portfolio.db              # SQLite database for portfolio & alerts (gitignored)
├── .credentials.json         # Bcrypt-hashed passcode (0o600, gitignored)
├── .secret_key               # Flask session secret (auto-generated, 0o600)
├── analysis/                 # Core analysis modules
│   ├── __init__.py
│   ├── technical.py          # RSI, MACD, Bollinger, ATR, OBV, ADX, VWAP, MFI
│   ├── fundamental.py        # P/E, P/B, PEG, margins, growth, debt ratios
│   ├── sentiment.py          # VADER + financial lexicon on Google News RSS / Yahoo
│   ├── macro.py              # VIX, treasury yields, dollar, gold, oil, crypto, sectors
│   ├── recommender.py        # Composite scoring with regime-adjusted weights
│   ├── risk.py               # Sharpe, Sortino, max drawdown, VaR, Calmar
│   ├── levels.py             # Fibonacci retracements, pivot points
│   ├── earnings.py           # Earnings calendar, beat/miss history
│   ├── briefing.py           # Morning briefing, unusual volume, breakout scanners, dynamic economic calendar
│   ├── options.py            # Options chain analysis — IV, put/call ratio, max pain, unusual activity
│   ├── backtest.py           # Backtesting engine — signal-based and composite strategies
│   └── portfolio_db.py       # SQLite portfolio tracker, holdings CRUD, alerts, correlation analysis
├── templates/
│   ├── index.html            # Main dashboard (multi-tab SPA, 10 views)
│   └── login.html            # Passcode auth UI
├── static/
│   ├── css/style.css         # Dark/Light theme with CSS variables, mobile responsive
│   └── js/app.js             # Frontend logic, Chart.js rendering, SSE, portfolio, alerts
└── tests/
    ├── __init__.py
    ├── conftest.py            # Shared pytest fixtures (mock data, temp DB)
    └── test_analysis.py       # 95 tests across cache, technical, fundamental, security, portfolio, options, briefing
```

## Running the App

```bash
pip install -r requirements.txt
python app.py
# Accessible at http://localhost:5050
```

For production:
```bash
FLASK_ENV=production python app.py
# Runs with debug=False on 0.0.0.0:5050
```

First-time users set a passcode (6+ chars, bcrypt-hashed). Session timeout: 60 minutes.

## Running Tests

```bash
pytest tests/ -v
```

## Key API Routes

All protected routes require login session:

### Core Analysis
| Route | Purpose |
|-------|---------|
| `/api/analyze/<ticker>` | Full multi-factor stock analysis (parallel execution) |
| `/api/quick-scan` | Scan watchlist, ranked by composite score (parallel fetch) |
| `/api/market-overview` | VIX, yields, regime, market outlook |
| `/api/compare` | Side-by-side stock comparison |
| `/api/trending-sectors` | Sector performance (1W/1M/3M) |
| `/api/heatmap` | Visual sector & stock snapshot |
| `/api/budget-scan` | Budget-aware scanner with profit estimates |
| `/api/morning-briefing` | Daily market movers & alerts |
| `/api/fear-greed` | Composite market sentiment gauge |
| `/api/unusual-volume` | Institutional activity detection |
| `/api/breakouts` | 52-week high/low candidates |
| `/api/economic-calendar` | Upcoming market-moving events (dynamically generated) |

### Options & Backtesting
| Route | Purpose |
|-------|---------|
| `/api/options/<ticker>` | Options analysis — IV, put/call ratio, max pain, unusual activity |
| `/api/backtest/<ticker>` | Backtest recommendation signals (params: period, capital, strategy) |

### Portfolio Tracker
| Route | Method | Purpose |
|-------|--------|---------|
| `/api/portfolio` | GET | Get holdings, P&L, allocation |
| `/api/portfolio/add` | POST | Add holding (ticker, shares, cost_basis, date) |
| `/api/portfolio/remove` | POST | Remove holding by ID |
| `/api/portfolio/update` | POST | Update shares, cost basis, or notes |
| `/api/portfolio/correlation` | GET | Correlation matrix & diversification score |

### Alerts
| Route | Method | Purpose |
|-------|--------|---------|
| `/api/alerts` | GET | List all alerts |
| `/api/alerts/add` | POST | Create alert (price_above, price_below, pct_change, volume_spike) |
| `/api/alerts/delete` | POST | Delete alert by ID |
| `/api/alerts/check` | GET | Check & trigger alerts against current prices |
| `/api/alerts/reset` | POST | Reset a triggered alert |

### Export & Streaming
| Route | Purpose |
|-------|---------|
| `/api/export/csv/<ticker>` | Download 1-year price data as CSV |
| `/api/export/report/<ticker>` | Download full analysis report as JSON |
| `/api/stream/prices` | Server-Sent Events (SSE) real-time price stream (15s interval) |

### Cache Management
| Route | Method | Purpose |
|-------|--------|---------|
| `/api/cache/stats` | GET | Cache hit rates and sizes |
| `/api/cache/clear` | POST | Clear all caches |

Auth routes: `/login`, `/auth/setup`, `/auth/login`, `/auth/logout`, `/auth/change-passcode`

## Analysis Flow

1. User searches a ticker
2. Backend checks TTL cache, fetches via yfinance with retry logic (3 attempts, exponential backoff)
3. Runs all analysis modules in parallel via ThreadPoolExecutor (technical, fundamental, sentiment, macro, risk, levels, earnings, gaps)
4. Recommendation engine detects market regime (BULL/BEAR/SIDEWAYS)
5. Adjusts weights per regime, calculates composite score (-10 to +10)
6. Returns JSON: action, confidence, price targets, timing, risk factors
7. Frontend renders charts (price, RSI, MACD, MFI, drawdown) and metrics
8. User can additionally load options analysis, run backtests, export data

## Caching Architecture

Four separate TTL caches to minimize yfinance API calls:

| Cache | TTL | Purpose |
|-------|-----|---------|
| `price_cache` | 2 min | Stock price history |
| `info_cache` | 10 min | Company info (slower to change) |
| `analysis_cache` | 5 min | Computed analysis results |
| `macro_cache` | 3 min | Macro indicator data |

## Security Architecture

- **Auth:** Passcode-based with bcrypt (12 rounds), stored in `.credentials.json`
- **Rate limiting:** 10/min login, 5/min passcode change, 200/min default
- **CSRF:** flask-wtf on forms; API endpoints exempt (session auth)
- **Headers:** CSP, HSTS, X-Frame-Options via flask-talisman
- **Input:** `sanitize_ticker()` — alphanumeric + dash/dot only, max 10 chars
- **Sessions:** HTTP-only cookies, SameSite=Lax, 60-min timeout
- **Logging:** Structured logging to `stockpulse.log` + console

## Frontend Architecture

10 tabs in the SPA: Dashboard, Portfolio, Budget Picks, Scanner, Heatmap, Sectors, Compare, Watchlist, Alerts, Settings.

- **Theme toggle:** Dark/Light mode via CSS variables, saved in localStorage
- **Mobile responsive:** 3 breakpoints (480px, 768px, 1024px) with table scroll wrappers
- **Real-time prices:** SSE stream on watchlist (15s interval)
- **Notifications:** Toast system for success/error/warning feedback
- **Export:** CSV data download + JSON report download from analysis view

## Data Sources

All data comes from Yahoo Finance (yfinance) and Google News RSS — no paid API keys required. News sentiment uses VADER with 50+ financial-specific term enhancements.

## Coding Conventions

- Python analysis modules return dicts with standardized keys (`signal`, `score`, `details`)
- Signals use: STRONG BUY / BUY / HOLD / SELL / STRONG SELL
- Frontend uses vanilla JS with fetch() for API calls, Chart.js for visualization
- CSS variables for theming (dark/light), consistent design tokens
- Watchlist stored client-side in localStorage
- Portfolio data stored server-side in SQLite
- Error handling wraps yfinance calls with try/except + tenacity retry, returns graceful fallbacks
- Parallel fetching via ThreadPoolExecutor for multi-stock operations

## Known Limitations

- yfinance data may lag; not guaranteed real-time (SSE helps but still polls)
- Rate limiting uses memory store (not suitable for distributed deployment — use Redis in production)
- Single-user session-based auth (not multi-user database)
- Portfolio DB is SQLite (fine for single-user, not for concurrent multi-user)
- Background alert checker runs in a daemon thread (not a proper task queue)
