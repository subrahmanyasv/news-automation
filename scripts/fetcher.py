# ─────────────────────────────────────────────
#  AGENT 1 — Fetcher Agent
#
#  Job    : Fetch raw articles from Google News RSS
#  Input  : list of topic strings
#  Output : list of raw article dicts
#  LLM    : No
# ─────────────────────────────────────────────

import requests
import xml.etree.ElementTree as ET     # For parsing RSS XML
from datetime import datetime, timezone
from urllib.parse import quote
import logging

logger = logging.getLogger(__name__)


def fetcher_agent(topics: list[str]) -> list[dict]:
    """
    Fetches raw articles from Google News RSS for each topic.

    Args:
        topics: List of topic search strings e.g. ["AI technology", "India finance"]

    Returns:
        List of article dicts:
        [
            {
                "topic":        str,   # original topic query
                "title":        str,
                "url":          str,
                "source":       str,   # publisher name
                "published_at": datetime,
                "summary":      str,   # RSS snippet (not LLM summary yet)
            },
            ...
        ]
    """
    all_articles = []

    for topic in topics:
        logger.info(f"Fetching news for topic: {topic}")
        articles = _fetch_topic(topic)
        all_articles.extend(articles)
        logger.info(f"  → Fetched {len(articles)} articles")

    logger.info(f"Fetcher Agent complete. Total raw articles: {len(all_articles)}")
    return all_articles


def _fetch_topic(topic: str) -> list[dict]:
    """Fetches articles for a single topic from Google News RSS."""

    # Google News RSS URL — no API key needed
    encoded_topic = quote(topic)
    url = f"https://news.google.com/rss/search?q={encoded_topic}&hl=en-IN&gl=IN&ceid=IN:en"

    try:
        response = requests.get(url, timeout=10, headers={
            "User-Agent": "Mozilla/5.0 (compatible; NewsAgent/1.0)"
        })
        response.raise_for_status()
    except requests.RequestException as e:
        logger.error(f"Failed to fetch RSS for topic '{topic}': {e}")
        return []   # Gracefully skip this topic if source is down

    return _parse_rss(response.text, topic)


def _parse_rss(xml_text: str, topic: str) -> list[dict]:
    """Parses RSS XML and returns list of article dicts."""
    articles = []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        logger.error(f"Failed to parse RSS XML: {e}")
        return []

    # RSS structure: <rss><channel><item>...</item></channel></rss>
    channel = root.find("channel")
    if channel is None:
        return []

    for item in channel.findall("item"):
        title        = _get_text(item, "title")
        url          = _get_text(item, "link")
        pub_date_str = _get_text(item, "pubDate")
        description  = _get_text(item, "description")
        source_el    = item.find("source")
        source       = source_el.text if source_el is not None else "Unknown"

        # Skip if missing essential fields
        if not title or not url:
            continue

        published_at = _parse_date(pub_date_str)

        articles.append({
            "topic":        topic,
            "title":        _clean_title(title),
            "url":          url,
            "source":       source,
            "published_at": published_at,
            "snippet":      _clean_html(description or ""),
            "summary":      None,   # Filled by Summarizer Agent later
        })

    return articles


# ── Helpers ───────────────────────────────────

def _get_text(element, tag: str) -> str:
    """Safely get text from an XML element."""
    child = element.find(tag)
    return child.text.strip() if child is not None and child.text else ""


def _parse_date(date_str: str) -> datetime:
    """Parse RSS pubDate string to datetime. Returns now() if parsing fails."""
    formats = [
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S GMT",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except (ValueError, TypeError):
            continue
    return datetime.now(timezone.utc)   # Fallback


def _clean_title(title: str) -> str:
    """Google News titles often contain ' - Publisher Name'. Strip it."""
    if " - " in title:
        return title.rsplit(" - ", 1)[0].strip()
    return title.strip()


def _clean_html(text: str) -> str:
    """Strip basic HTML tags from RSS description snippets."""
    import re
    clean = re.sub(r"<[^>]+>", "", text)
    return clean.strip()


# ── Local test ────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_topics = ["Artificial Intelligence", "India finance"]
    articles = fetcher_agent(test_topics)
    for a in articles[:3]:
        print(f"\n[{a['topic']}] {a['title']}")
        print(f"  Source: {a['source']} | Published: {a['published_at']}")
        print(f"  URL: {a['url']}")
