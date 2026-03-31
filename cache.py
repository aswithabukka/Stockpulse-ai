"""
StockPulse Cache Layer
Simple TTL-based in-memory cache for yfinance data.
Prevents redundant API calls and speeds up repeated lookups.
"""

import time
import threading
import logging

logger = logging.getLogger(__name__)


class TTLCache:
    """Thread-safe in-memory cache with per-key TTL expiration."""

    def __init__(self, default_ttl=300):
        """
        Args:
            default_ttl: Default time-to-live in seconds (5 minutes).
        """
        self._store = {}
        self._lock = threading.Lock()
        self.default_ttl = default_ttl
        self.hits = 0
        self.misses = 0

    def get(self, key):
        """Get a cached value. Returns None if expired or missing."""
        with self._lock:
            if key in self._store:
                value, expiry = self._store[key]
                if time.time() < expiry:
                    self.hits += 1
                    return value
                else:
                    del self._store[key]
            self.misses += 1
            return None

    def set(self, key, value, ttl=None):
        """Cache a value with optional custom TTL."""
        ttl = ttl if ttl is not None else self.default_ttl
        with self._lock:
            self._store[key] = (value, time.time() + ttl)

    def delete(self, key):
        """Remove a specific key."""
        with self._lock:
            self._store.pop(key, None)

    def clear(self):
        """Clear all cached data."""
        with self._lock:
            self._store.clear()
            self.hits = 0
            self.misses = 0

    def cleanup(self):
        """Remove all expired entries."""
        now = time.time()
        with self._lock:
            expired = [k for k, (_, exp) in self._store.items() if now >= exp]
            for k in expired:
                del self._store[k]
            if expired:
                logger.debug(f"Cache cleanup: removed {len(expired)} expired entries")

    @property
    def size(self):
        return len(self._store)

    @property
    def stats(self):
        total = self.hits + self.misses
        hit_rate = (self.hits / total * 100) if total > 0 else 0
        return {
            "size": self.size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": f"{hit_rate:.1f}%"
        }


# Global cache instances with different TTLs
price_cache = TTLCache(default_ttl=120)      # 2 min for price data
info_cache = TTLCache(default_ttl=600)       # 10 min for company info
analysis_cache = TTLCache(default_ttl=300)   # 5 min for analysis results
macro_cache = TTLCache(default_ttl=180)      # 3 min for macro data


def cached_history(ticker_symbol, period="1y", ttl=None):
    """Fetch stock history with caching."""
    import yfinance as yf
    key = f"hist:{ticker_symbol}:{period}"
    cached = price_cache.get(key)
    if cached is not None:
        return cached
    stock = yf.Ticker(ticker_symbol)
    hist = stock.history(period=period)
    if not hist.empty:
        price_cache.set(key, hist, ttl=ttl)
    return hist


def cached_info(ticker_symbol, ttl=None):
    """Fetch stock info with caching."""
    import yfinance as yf
    key = f"info:{ticker_symbol}"
    cached = info_cache.get(key)
    if cached is not None:
        return cached
    stock = yf.Ticker(ticker_symbol)
    info = stock.info
    if info:
        info_cache.set(key, info, ttl=ttl)
    return info


def cached_ticker(ticker_symbol):
    """Get a yfinance Ticker object (not cached, but provides access to cached data)."""
    import yfinance as yf
    return yf.Ticker(ticker_symbol)


def get_all_cache_stats():
    """Return stats for all cache instances."""
    return {
        "price_cache": price_cache.stats,
        "info_cache": info_cache.stats,
        "analysis_cache": analysis_cache.stats,
        "macro_cache": macro_cache.stats,
    }
