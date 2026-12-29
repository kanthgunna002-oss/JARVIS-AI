
import feedparser
from datetime import datetime, timezone, timedelta
import calendar

NEWS_CATEGORIES = {
    "INDEX NEWS": (
        "NIFTY OR BANK NIFTY OR SENSEX OR INDIA VIX"
    ),
    "SECTOR NEWS": (
        "Indian banking OR IT sector OR auto sector OR "
        "pharma sector OR metals India market"
    ),
    "STOCK NEWS": (
        "NSE stocks earnings results Indian companies"
    ),
}

POSITIVE_WORDS = [
    "gain", "gains", "surge", "rally", "rise",
    "bullish", "profit", "growth", "strong",
    "positive", "upgrade", "breakout"
]

NEGATIVE_WORDS = [
    "fall", "falls", "crash", "decline", "loss",
    "bearish", "weak", "negative", "downgrade",
    "selloff", "correction", "breach"
]


def get_sentiment(title):
    text = title.lower()

    positive = sum(word in text for word in POSITIVE_WORDS)
    negative = sum(word in text for word in NEGATIVE_WORDS)

    if positive > negative:
        return "POSITIVE"
    elif negative > positive:
        return "NEGATIVE"
    return "NEUTRAL"


def get_market_news(hours=24, limit=20):
    results = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    for category, query in NEWS_CATEGORIES.items():
        url = (
            "https://news.google.com/rss/search?q="
            + query.replace(" ", "+")
            + "&hl=en-IN&gl=IN&ceid=IN:en"
        )

        try:
            feed = feedparser.parse(url)

            if feed.bozo and not feed.entries:
                continue

            for entry in feed.entries:
                published_struct = entry.get("published_parsed")

                if not published_struct:
                    continue

                published = datetime.fromtimestamp(
                    calendar.timegm(published_struct),
                    tz=timezone.utc
                )

                if published < cutoff:
                    continue

                if published > datetime.now(timezone.utc):
                    continue

                title = entry.get("title", "No title")

                results.append({
                    "category": category,
                    "source": entry.get("source", {}).get(
                        "title", "Google News"
                    ),
                    "title": title,
                    "sentiment": get_sentiment(title),
                    "published": published.isoformat(),
                    "link": entry.get("link", "")
                })

        except Exception as error:
            print(category, "ERROR:", error)

    results.sort(
        key=lambda item: item["published"],
        reverse=True
    )

    return results[:limit]


if __name__ == "__main__":
    news = get_market_news()

    print("\nJARVIS MULTI-CATEGORY NEWS")
    print("=" * 55)

    if not news:
        print("NEWS DATA UNAVAILABLE")

    for item in news:
        print("\nCategory:", item["category"])
        print("Source:", item["source"])
        print("Title:", item["title"])
        print("Sentiment:", item["sentiment"])
        print("Published:", item["published"])
        print("Link:", item["link"])
