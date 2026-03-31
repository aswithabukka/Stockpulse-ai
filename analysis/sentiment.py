"""
News Sentiment Analysis Engine
Fetches recent news and analyzes sentiment using NLTK VADER
with financial-specific enhancements.

Removed: Finnhub demo token (unreliable, rate-limited).
Primary: Google News RSS (free, no key needed).
Fallback: Yahoo Finance news via yfinance.
"""

import requests
from datetime import datetime, timedelta

try:
    import nltk
    from nltk.sentiment.vader import SentimentIntensityAnalyzer

    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        nltk.download("vader_lexicon", quiet=True)

    _sia = SentimentIntensityAnalyzer()

    # Enhance VADER with financial-specific terms
    # These adjustments make sentiment scores more accurate for market news
    _financial_lexicon = {
        "bull": 2.0, "bullish": 2.5, "rally": 2.0, "surge": 2.5,
        "breakout": 2.0, "upgrade": 2.5, "outperform": 2.0,
        "beat": 1.5, "beats": 1.5, "exceeded": 1.5, "record": 1.5,
        "growth": 1.0, "momentum": 1.0, "strong": 1.0,
        "dividend": 1.0, "buyback": 1.5, "acquisition": 0.5,
        "innovation": 1.0, "partnership": 0.8, "expansion": 1.0,

        "bear": -2.0, "bearish": -2.5, "crash": -3.0, "plunge": -2.5,
        "selloff": -2.5, "sell-off": -2.5, "downgrade": -2.5,
        "underperform": -2.0, "miss": -1.5, "misses": -1.5, "missed": -1.5,
        "decline": -1.5, "recession": -2.5, "layoff": -1.5, "layoffs": -2.0,
        "bankruptcy": -3.5, "default": -3.0, "fraud": -3.5, "scandal": -3.0,
        "lawsuit": -1.5, "investigation": -1.5, "probe": -1.5,
        "tariff": -1.0, "tariffs": -1.0, "sanctions": -1.5,
        "debt": -0.5, "loss": -1.5, "losses": -1.5,
        "warning": -1.5, "guidance": -0.3, "cut": -1.0, "cuts": -1.0,
        "volatile": -0.8, "volatility": -0.5, "uncertainty": -1.0,
        "overvalued": -1.5, "bubble": -2.0, "correction": -1.5,

        "fed": 0.0, "rates": 0.0, "inflation": -0.5,
        "ipo": 0.5, "merger": 0.5, "split": 0.3,
    }
    _sia.lexicon.update(_financial_lexicon)

except Exception:
    _sia = None


def analyze_news_sentiment(ticker: str, company_name: str = "") -> dict:
    """Fetch news and compute sentiment for a stock ticker."""
    articles = _fetch_news(ticker, company_name)
    if not articles:
        return {
            "overall_sentiment": "NEUTRAL",
            "sentiment_score": 0,
            "article_count": 0,
            "articles": [],
            "summary": "No recent news found for this stock."
        }

    analyzed = []
    total_score = 0

    for article in articles[:15]:
        title = article.get("title", "")
        description = article.get("description", "") or ""
        text = f"{title}. {description}"

        if _sia:
            scores = _sia.polarity_scores(text)
            compound = scores["compound"]
        else:
            compound = 0

        sentiment = "POSITIVE" if compound > 0.1 else "NEGATIVE" if compound < -0.1 else "NEUTRAL"

        analyzed.append({
            "title": title,
            "source": article.get("source", ""),
            "published": article.get("published", ""),
            "url": article.get("url", ""),
            "sentiment": sentiment,
            "score": round(compound, 3)
        })
        total_score += compound

    avg_score = total_score / len(analyzed) if analyzed else 0

    if avg_score > 0.15:
        overall = "BULLISH"
    elif avg_score > 0.05:
        overall = "SLIGHTLY BULLISH"
    elif avg_score < -0.15:
        overall = "BEARISH"
    elif avg_score < -0.05:
        overall = "SLIGHTLY BEARISH"
    else:
        overall = "NEUTRAL"

    pos_count = sum(1 for a in analyzed if a["sentiment"] == "POSITIVE")
    neg_count = sum(1 for a in analyzed if a["sentiment"] == "NEGATIVE")
    neu_count = sum(1 for a in analyzed if a["sentiment"] == "NEUTRAL")

    return {
        "overall_sentiment": overall,
        "sentiment_score": round(avg_score, 3),
        "article_count": len(analyzed),
        "positive_count": pos_count,
        "negative_count": neg_count,
        "neutral_count": neu_count,
        "articles": analyzed[:10],
        "summary": f"News sentiment is {overall.lower()} based on {len(analyzed)} articles ({pos_count} positive, {neg_count} negative, {neu_count} neutral)."
    }


def _fetch_news(ticker: str, company_name: str = "") -> list:
    """Fetch news articles from free sources."""
    articles = []

    # Primary: Google News RSS (free, reliable, no API key)
    try:
        articles.extend(_fetch_google_news_rss(ticker, company_name))
    except Exception:
        pass

    # Fallback: Yahoo Finance news via yfinance
    if len(articles) < 5:
        try:
            articles.extend(_fetch_yahoo_news(ticker))
        except Exception:
            pass

    return articles


def _fetch_google_news_rss(ticker: str, company_name: str = "") -> list:
    """Fetch news from Google News RSS feed."""
    import xml.etree.ElementTree as ET

    query = f"{ticker} stock" if not company_name else f"{company_name} {ticker} stock"
    url = f"https://news.google.com/rss/search?q={query}+when:7d&hl=en-US&gl=US&ceid=US:en"

    resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
    if resp.status_code == 200:
        root = ET.fromstring(resp.text)
        items = root.findall(".//item")
        return [
            {
                "title": item.find("title").text if item.find("title") is not None else "",
                "description": "",
                "source": item.find("source").text if item.find("source") is not None else "",
                "published": item.find("pubDate").text if item.find("pubDate") is not None else "",
                "url": item.find("link").text if item.find("link") is not None else ""
            }
            for item in items[:15]
        ]
    return []


def _fetch_yahoo_news(ticker: str) -> list:
    """Fetch news from Yahoo Finance via yfinance."""
    try:
        import yfinance as yf
        stock = yf.Ticker(ticker)
        news = stock.news
        if not news:
            return []
        return [
            {
                "title": item.get("title", ""),
                "description": item.get("summary", item.get("description", "")),
                "source": item.get("publisher", ""),
                "published": datetime.fromtimestamp(item["providerPublishTime"]).strftime("%Y-%m-%d %H:%M") if "providerPublishTime" in item else "",
                "url": item.get("link", "")
            }
            for item in news[:10]
        ]
    except Exception:
        return []
