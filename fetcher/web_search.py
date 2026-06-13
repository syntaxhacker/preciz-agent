import os
import requests
from datetime import datetime, timezone
from urllib.parse import urlparse

SEARXNG_URL = os.getenv("SEARXNG_URL", "http://localhost:4000")


def _extract_domain(url):
    try:
        return urlparse(url).hostname or "unknown"
    except Exception:
        return "unknown"


def search_news(query, limit=10, searxng_url=None):
    url = (searxng_url or SEARXNG_URL).rstrip("/") + "/search"
    params = {
        "q": query,
        "format": "json",
        "categories": "news",
        "language": "en-US",
        "pageno": 1,
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Redisum/1.0",
        "X-Forwarded-For": "127.0.0.1",
    }
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        raise RuntimeError(f"SearXNG request failed: {e}")

    results = data.get("results", [])
    posts = []
    for item in results[:limit]:
        published = item.get("publishedDate", "")
        article_url = item.get("url", "")
        posts.append({
            "id": article_url or str(hash(item.get("title", ""))),
            "title": item.get("title", "Untitled"),
            "selftext": item.get("content", ""),
            "score": 0,
            "num_comments": 0,
            "created_utc": _parse_date(published),
            "url": article_url,
            "permalink": article_url,
            "author": _extract_domain(article_url),
        })
    return posts


def _parse_date(date_str):
    if not date_str:
        return datetime.now(timezone.utc).timestamp()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(date_str, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    return datetime.now(timezone.utc).timestamp()
