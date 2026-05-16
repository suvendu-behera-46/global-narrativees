"""
News Collector Module
─────────────────────
Fetches articles from NewsAPI within a given time window,
deduplicates against previously posted titles, and returns
a clean list ready for the content engine.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)


# ── Deduplication helpers ─────────────────────────────────────────────────────

def _load_posted_titles() -> set[str]:
    """Return the set of article titles already used in previous posts."""
    if not os.path.exists(config.POSTED_TITLES_FILE):
        return set()
    with open(config.POSTED_TITLES_FILE, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return set(data.get("titles", []))


def _save_posted_titles(titles: set[str]) -> None:
    os.makedirs(config.STORAGE_DIR, exist_ok=True)
    with open(config.POSTED_TITLES_FILE, "w", encoding="utf-8") as fh:
        json.dump({"titles": sorted(titles)}, fh, indent=2)


def mark_titles_as_posted(titles: list[str]) -> None:
    """Call this after a successful post to prevent reuse."""
    existing = _load_posted_titles()
    existing.update(titles)
    # Keep only the last 500 titles to prevent unbounded growth
    if len(existing) > 500:
        existing = set(list(existing)[-500:])
    _save_posted_titles(existing)


# ── Fetching ──────────────────────────────────────────────────────────────────

def _fetch_articles(query: str, from_dt: datetime, to_dt: datetime) -> list[dict[str, Any]]:
    """
    Call NewsAPI /v2/everything for a single query term.
    Returns raw article dicts.
    """
    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "from": from_dt.strftime("%Y-%m-%dT%H:%M:%S"),
        "to": to_dt.strftime("%Y-%m-%dT%H:%M:%S"),
        "language": config.NEWS_LANGUAGE,
        "sortBy": "relevancy",
        "pageSize": config.NEWS_PAGE_SIZE,
        "apiKey": config.NEWS_API_KEY,
    }

    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    if data.get("status") != "ok":
        logger.warning("NewsAPI returned status=%s for query=%r", data.get("status"), query)
        return []

    return data.get("articles", [])


def _deduplicate(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove articles with titles already posted and internal duplicates."""
    posted = _load_posted_titles()
    seen: set[str] = set()
    clean: list[dict[str, Any]] = []

    for article in articles:
        title: str = (article.get("title") or "").strip()
        if not title or title == "[Removed]":
            continue
        if title in posted:
            logger.debug("Skipping already-posted article: %s", title)
            continue
        if title in seen:
            continue
        seen.add(title)
        clean.append(article)

    return clean


def _format_article(article: dict[str, Any]) -> dict[str, str]:
    """Normalise a raw NewsAPI article into a simple dict."""
    return {
        "title": (article.get("title") or "").strip(),
        "description": (article.get("description") or "").strip(),
        "content": (article.get("content") or "").strip(),
        "url": article.get("url", ""),
        "source": (article.get("source") or {}).get("name", ""),
        "published_at": article.get("publishedAt", ""),
    }


# ── Public API ────────────────────────────────────────────────────────────────

def collect_news(from_dt: datetime, to_dt: datetime) -> list[dict[str, str]]:
    """
    Fetch, deduplicate, and return articles published between
    *from_dt* and *to_dt* (both should be timezone-aware UTC datetimes).

    Returns a list of normalised article dicts (max ~50 articles across
    all topics, sorted by recency).
    """
    all_articles: list[dict[str, Any]] = []

    for topic in config.NEWS_TOPICS:
        logger.info("Fetching news for topic: %s", topic)
        try:
            articles = _fetch_articles(topic, from_dt, to_dt)
            all_articles.extend(articles)
        except requests.RequestException as exc:
            logger.error("Failed to fetch news for %r: %s", topic, exc)

    if not all_articles:
        logger.warning("No articles fetched for window %s → %s", from_dt, to_dt)
        logger.info("Retrying with a broader 7-day lookback window…")

        broader_from = max(from_dt - timedelta(days=7), datetime.now(timezone.utc) - timedelta(days=14))
        for topic in config.NEWS_TOPICS:
            try:
                articles = _fetch_articles(topic, broader_from, to_dt)
                all_articles.extend(articles)
            except requests.RequestException as exc:
                logger.error("Failed to fetch fallback news for %r: %s", topic, exc)

        if not all_articles:
            logger.warning("No articles fetched even after fallback window %s → %s", broader_from, to_dt)
            return []

    # Sort by publishedAt descending (newest first)
    all_articles.sort(
        key=lambda a: a.get("publishedAt") or "",
        reverse=True,
    )

    clean = _deduplicate(all_articles)
    if not clean and all_articles:
        logger.warning(
            "All fetched articles were already posted. Reusing recent articles to keep pipeline active."
        )
        clean = all_articles[: min(10, len(all_articles))]

    formatted = [_format_article(a) for a in clean]

    logger.info("Collected %d unique articles after deduplication", len(formatted))
    return formatted
