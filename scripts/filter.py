# ─────────────────────────────────────────────
#  AGENT 2 — Filter Agent
#
#  Job    : Remove noise, deduplicate, rank, pick top N per topic
#  Input  : Raw article list from Fetcher Agent
#  Output : Cleaned, ranked, top N articles per topic
#  LLM    : No — pure Python logic
# ─────────────────────────────────────────────

from datetime import datetime, timezone, timedelta
from collections import defaultdict
import logging
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import MAX_ARTICLES_PER_TOPIC, MAX_ARTICLE_AGE_HOURS

logger = logging.getLogger(__name__)


def filter_agent(raw_articles: list[dict]) -> list[dict]:
    """
    Filters and ranks articles.

    Pipeline:
        1. Drop articles older than MAX_ARTICLE_AGE_HOURS
        2. Drop duplicates (same/similar title)
        3. Score each article by relevance
        4. Keep top MAX_ARTICLES_PER_TOPIC per topic

    Args:
        raw_articles: Output from fetcher_agent()

    Returns:
        Filtered and ranked article list
    """
    logger.info(f"Filter Agent received {len(raw_articles)} raw articles")

    # Step 1 — Drop old articles
    fresh = _filter_by_age(raw_articles)
    logger.info(f"  After age filter: {len(fresh)}")

    # Step 2 — Deduplicate
    unique = _deduplicate(fresh)
    logger.info(f"  After deduplication: {len(unique)}")

    # Step 3 — Score each article
    scored = _score_articles(unique)

    # Step 4 — Pick top N per topic
    top = _pick_top_per_topic(scored)
    logger.info(f"Filter Agent complete. Kept {len(top)} articles")

    return top


# ── Step 1: Age Filter ────────────────────────

def _filter_by_age(articles: list[dict]) -> list[dict]:
    """Drop articles older than MAX_ARTICLE_AGE_HOURS."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_ARTICLE_AGE_HOURS)
    fresh = []

    for article in articles:
        pub = article.get("published_at")
        if pub is None:
            fresh.append(article)   # Keep if date unknown
            continue

        # Make offset-aware if naive
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)

        if pub >= cutoff:
            fresh.append(article)

    return fresh


# ── Step 2: Deduplication ─────────────────────

def _deduplicate(articles: list[dict]) -> list[dict]:
    """
    Remove duplicate articles based on title similarity.
    Strategy: normalize title → keep first occurrence only.
    """
    seen_titles = set()
    unique = []

    for article in articles:
        normalized = _normalize_title(article["title"])
        if normalized not in seen_titles:
            seen_titles.add(normalized)
            unique.append(article)

    return unique


def _normalize_title(title: str) -> str:
    """Normalize title for deduplication comparison."""
    import re
    # Lowercase, remove punctuation, collapse spaces
    title = title.lower()
    title = re.sub(r"[^\w\s]", "", title)
    title = re.sub(r"\s+", " ", title).strip()
    # Use first 8 words as fingerprint (same story, different wording)
    words = title.split()[:8]
    return " ".join(words)


# ── Step 3: Relevance Scoring ─────────────────

# Keywords that boost relevance score per topic theme
TOPIC_KEYWORDS = {
    "artificial intelligence": ["ai", "llm", "model", "gpt", "claude", "gemini",
                                 "machine learning", "deep learning", "neural",
                                 "openai", "anthropic", "google deepmind"],
    "technology":              ["tech", "software", "hardware", "startup", "app",
                                 "platform", "developer", "coding", "programming"],
    "science":                 ["research", "study", "discovery", "scientists",
                                 "experiment", "published", "journal", "nasa",
                                 "breakthrough", "biology", "physics", "climate"],
    "india":                   ["india", "indian", "rbi", "sebi", "nifty", "sensex",
                                 "rupee", "crore", "lakh", "budget", "modi"],
    "finance":                 ["market", "stock", "fund", "invest", "economy",
                                 "gdp", "inflation", "interest rate", "bank",
                                 "ipo", "equity", "bond", "mutual fund"],
}


def _score_articles(articles: list[dict]) -> list[dict]:
    """Score each article by relevance. Higher = more relevant."""
    for article in articles:
        article["score"] = _compute_score(article)
    return articles


def _compute_score(article: dict) -> float:
    """
    Scoring factors:
        +2  per matching keyword in title
        +1  per matching keyword in snippet
        +1  if published within last 6 hours (recency bonus)
        +0.5 if from a known reputable source
    """
    score = 0.0
    title   = article.get("title", "").lower()
    snippet = article.get("snippet", "").lower()
    topic   = article.get("topic", "").lower()

    # Keyword matching — check all keyword groups relevant to this topic
    for theme, keywords in TOPIC_KEYWORDS.items():
        if theme in topic:
            for kw in keywords:
                if kw in title:
                    score += 2.0
                if kw in snippet:
                    score += 1.0

    # Recency bonus
    pub = article.get("published_at")
    if pub:
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - pub).total_seconds() / 3600
        if age_hours <= 6:
            score += 1.0

    # Source reputation bonus
    reputable_sources = [
        "reuters", "bloomberg", "economic times", "mint", "hindu",
        "bbc", "techcrunch", "wired", "nature", "science", "ndtv"
    ]
    source = article.get("source", "").lower()
    if any(s in source for s in reputable_sources):
        score += 0.5

    return score


# ── Step 4: Pick Top N Per Topic ──────────────

def _pick_top_per_topic(articles: list[dict]) -> list[dict]:
    """Group by topic, sort by score descending, keep top N."""
    grouped = defaultdict(list)
    for article in articles:
        grouped[article["topic"]].append(article)

    result = []
    for topic, topic_articles in grouped.items():
        # Sort by score descending
        sorted_articles = sorted(topic_articles, key=lambda x: x["score"], reverse=True)
        top_n = sorted_articles[:MAX_ARTICLES_PER_TOPIC]
        result.extend(top_n)
        logger.info(f"  Topic '{topic}': kept {len(top_n)} articles")

    return result


# ── Local test ────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Simulate fetcher output
    from datetime import datetime, timezone, timedelta
    mock_articles = [
        {
            "topic": "Artificial Intelligence",
            "title": "OpenAI releases new GPT model",
            "url": "https://example.com/1",
            "source": "TechCrunch",
            "published_at": datetime.now(timezone.utc) - timedelta(hours=2),
            "snippet": "OpenAI announced a new LLM model today",
            "summary": None,
            "score": 0,
        },
        {
            "topic": "Artificial Intelligence",
            "title": "OpenAI releases new GPT model with improvements",  # Duplicate
            "url": "https://example.com/2",
            "source": "The Verge",
            "published_at": datetime.now(timezone.utc) - timedelta(hours=3),
            "snippet": "OpenAI's latest AI model is here",
            "summary": None,
            "score": 0,
        },
        {
            "topic": "India finance",
            "title": "RBI holds interest rates steady",
            "url": "https://example.com/3",
            "source": "Economic Times",
            "published_at": datetime.now(timezone.utc) - timedelta(hours=1),
            "snippet": "RBI monetary policy committee meeting outcome",
            "summary": None,
            "score": 0,
        },
    ]

    filtered = filter_agent(mock_articles)
    for a in filtered:
        print(f"\n[Score: {a['score']:.1f}] {a['title']}")
        print(f"  Source: {a['source']}")
