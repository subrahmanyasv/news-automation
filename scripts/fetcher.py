# ─────────────────────────────────────────────
#  AGENT 1 — Fetcher Agent
#
#  Job    : Fetch raw articles from Google News RSS
#  Input  : list of topic strings
#  Output : list of raw article dicts
#  LLM    : No
# ─────────────────────────────────────────────

import requests
import asyncio
import aiohttp
import time
import xml.etree.ElementTree as ET     # For parsing RSS XML
from datetime import datetime, timezone
from urllib.parse import quote
import logging

logger = logging.getLogger(__name__)


async def fetcher_agent(topics: list[str]) -> list[dict]:
    logger.info(f"Fetcher Agent started. Fetching articles for {len(topics)} topics...")
    all_articles = []

    async with aiohttp.ClientSession() as session:
        tasks = [_fetch_topic(session, topic) for topic in topics]
        results = await asyncio.gather(*tasks)

    for article in results:
        all_articles.extend(article)

    logger.info(f"Fetcher Agent complete. Total raw articles: {len(all_articles)}")
    return all_articles


async def _fetch_topic(session: aiohttp.ClientSession, topic: str) -> list[dict]:
    """Fetches articles for a single topic from Google News RSS."""
    encoded_topic = quote(topic)
    url = f"https://news.google.com/rss/search?q={encoded_topic}&hl=en-IN&gl=IN&ceid=IN:en"
    headers={"User-Agent": "Mozilla/5.0 (compatible; NewsAgent/1.0)"}

    try:
        timeout = aiohttp.ClientTimeout(total = 10)
        async with session.get(url, headers = headers, timeout = timeout) as response:
            response.raise_for_status()
            xml_text = await response.text()
    except Exception as e:
        logger.error(f"Failed to fetch RSS for topic '{topic}': {e}")
        return []

    return _parse_rss(xml_text, topic)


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

    test_topics = [ "Artificial Intelligence", "Machine Learning",]

    start = time.perf_counter()
    articles = asyncio.run(fetcher_agent(test_topics))
    end = time.perf_counter()
    
    print(f"Time taken: {end - start:.2f} seconds")
    # for a in articles[:3]:
    #     print(f"\n[{a['topic']}] {a['title']}")
        # print(f"  Source: {a['source']} | Published: {a['published_at']}")
        # print(f"  URL: {a['url']}")
