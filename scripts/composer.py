# ─────────────────────────────────────────────
#  AGENT 4 — Composer Agent
#
#  Job    : Assemble summarized articles into a clean HTML email
#  Input  : Summarized article list from Summarizer Agent
#  Output : HTML string ready to send
#  LLM    : No — pure templating
# ─────────────────────────────────────────────

from collections import defaultdict
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
import os
import logging
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

logger = logging.getLogger(__name__)

# Path to templates directory
TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")


def composer_agent(summarized_articles: list[dict]) -> str:
    """
    Composes a clean HTML email digest from summarized articles.

    Args:
        summarized_articles: Output from summarizer_agent()

    Returns:
        HTML string — the full email body
    """
    logger.info(f"Composer Agent received {len(summarized_articles)} articles")

    # Group articles by topic
    grouped = _group_by_topic(summarized_articles)

    # Render HTML using Jinja2 template
    html = _render_template(grouped, summarized_articles)

    logger.info("Composer Agent complete. Email HTML ready.")
    return html


def _group_by_topic(articles: list[dict]) -> dict:
    """Group articles by their topic, preserving insertion order."""
    grouped = defaultdict(list)
    for article in articles:
        # Use a clean topic label (strip query extras)
        topic_label = _clean_topic_label(article.get("topic", "General"))
        grouped[topic_label].append(article)
    return dict(grouped)


def _clean_topic_label(topic: str) -> str:
    """
    Convert raw topic query into a readable label.
    e.g. "Artificial Intelligence technology" → "Artificial Intelligence"
    """
    # Map raw queries to clean display names
    label_map = {
        "artificial intelligence technology": "Artificial Intelligence",
        "science discoveries":                "Science",
        "india finance markets economy":      "India Finance & Markets",
    }
    return label_map.get(topic.lower(), topic.title())


def _render_template(grouped_articles: dict, all_articles: list) -> str:
    """Render the Jinja2 HTML template with article data."""

    # Set up Jinja2 environment
    env = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        autoescape=True,    # Auto-escape HTML for safety
    )

    template = env.get_template("email.html")

    # Template context
    context = {
        "grouped_articles": grouped_articles,
        "total_articles":   len(all_articles),
        "topic_count":      len(grouped_articles),
        "date":             datetime.now().strftime("%A, %B %d, %Y"),
    }

    return template.render(**context)


# ── Local test ────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    mock_articles = [
        {
            "topic":   "Artificial Intelligence technology",
            "title":   "Google DeepMind releases AlphaFold 3",
            "url":     "https://example.com/1",
            "source":  "Nature",
            "summary": "DeepMind released AlphaFold 3, capable of predicting structures of all life molecules.\nThis could dramatically accelerate drug discovery and disease research.\nThe model is available to researchers via a dedicated web server.",
            "score":   6.5,
        },
        {
            "topic":   "India finance markets economy",
            "title":   "RBI holds repo rate at 6.5%",
            "url":     "https://example.com/2",
            "source":  "Economic Times",
            "summary": "The Reserve Bank of India kept the repo rate unchanged at 6.5% in its June meeting.\nThe decision reflects a cautious stance amid moderating inflation and global uncertainty.\nMarkets reacted positively, with Sensex gaining 200 points post-announcement.",
            "score":   5.0,
        },
    ]

    html = composer_agent(mock_articles)

    # Save to file for visual preview
    output_path = "/tmp/digest_preview.html"
    with open(output_path, "w") as f:
        f.write(html)

    print(f"Preview saved to: {output_path}")
    print(f"HTML length: {len(html)} characters")
