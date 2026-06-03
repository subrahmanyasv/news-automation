# ─────────────────────────────────────────────
#  AGENT 3 — Summarizer Agent
#
#  Job    : Summarize each article into 3 lines using LLM
#  Input  : Filtered article list from Filter Agent
#  Output : Same list with 'summary' field populated
#  LLM    : Yes — Gemini or Claude API
# ─────────────────────────────────────────────

import requests
import json
import logging
import sys
import os
import time

from config.settings import MAX_ARTICLES_PER_TOPIC, TOPICS

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    LLM_PROVIDER,
    GEMINI_MODEL, CLAUDE_MODEL,
    GEMINI_RETRY_ALLOWED,
)

# Load secrets from .env (GEMINI_API_KEY moved to environment)
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    # If python-dotenv is not installed, environment variables must be set externally
    pass

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

logger = logging.getLogger(__name__)


def summarizer_agent(filtered_articles: list[dict]) -> list[dict]:
    """
    Summarizes all articles in a single batch API call.
    
    This is more efficient than sequential calls:
    - Single API call instead of N calls for N articles
    - System prompt sent once instead of N times
    - Better token utilization and lower cost

    Args:
        filtered_articles: Output from filter_agent()

    Returns:
        Same list with 'summary' field filled for each article
    """
    logger.info(f"Summarizer Agent received {len(filtered_articles)} articles")

    if not filtered_articles:
        logger.info("No articles to summarize")
        return filtered_articles

    # Build batch request with all articles
    user_message = _build_batch_prompt(filtered_articles)

    # Make single API call to either Gemini or Claude
    if LLM_PROVIDER == "gemini":
        response_text = _call_gemini_batch(user_message)
    elif LLM_PROVIDER == "claude":
        response_text = _call_claude_batch(user_message)
    else:
        logger.error(f"Unknown LLM_PROVIDER: {LLM_PROVIDER}")
        return filtered_articles

    # Parse response and map summaries back to articles by index
    if response_text is None:
        logger.error("Gemini batch summarization failed after retries; using fallback summaries.")
        summaries = ["Summary unavailable." for _ in filtered_articles]
    else:
        summaries = _parse_batch_response(response_text, len(filtered_articles))

    for i, article in enumerate(filtered_articles):
        article["summary"] = summaries[i]

    logger.info("Summarizer Agent complete")
    return filtered_articles


# ── Batch Helpers ────────────────────────────────

def _build_batch_prompt(articles: list[dict]) -> str:
    """
    Build a numbered list of all articles for batch summarization.
    
    Format:
    1. Title: ...
       Snippet: ...
    2. Title: ...
       Snippet: ...
    ...
    """
    lines = []
    for i, article in enumerate(articles, 1):
        lines.append(f"{i}. Title: {article.get('title', '')}")
        lines.append(f"   Snippet: {article.get('snippet', 'No snippet available.')}")
        lines.append("")
    return "\n".join(lines)


def _get_system_prompt() -> str:
    """
    Get the system prompt for batch article summarization.
    Sent once for all articles instead of repeated in each call.
    """
    return """You are a professional news summarizer. For each article provided, create exactly 3 lines of summary.

Rules for each summary:
- Line 1: What happened (the core fact)
- Line 2: Why it matters or what the impact is
- Line 3: One key detail or context

Be factual. No opinions. No fluff. No bullet points. Just 3 plain lines per article.

You will receive a numbered list of articles. Return a numbered list of summaries in the exact same order.
Start your response with the numbered summaries directly (no preamble).

Format:
1. First line of summary
   Second line of summary
   Third line of summary
2. First line of summary
   Second line of summary
   Third line of summary
...
"""


# ── Batch Gemini API ────────────────────────────────

def _call_gemini_batch(user_message: str) -> str:
    """
    Make a single batch call to Google Gemini API with all articles.
    
    Free tier: 1 million tokens/day on gemini-1.5-flash
    Docs: https://ai.google.dev/api/generate-content
    """
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

    system_prompt = _get_system_prompt()
    
    max_tokens = (MAX_ARTICLES_PER_TOPIC * len(TOPICS) * 75) + 500

    payload = {
        "contents": [
            {
                "parts": [{"text": user_message}]
            }
        ],
        "system_instruction": {
            "parts": [{"text": system_prompt}]
        },
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": 0.2,        # Low temperature = factual, consistent
        }
    }

    def _send_once():
        try:
            response = requests.post(
                url,
                params={"key": GEMINI_API_KEY},
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip(), None

        except requests.HTTPError as he:
            status = getattr(getattr(he, 'response', None), 'status_code', None)
            logger.error(f"Gemini HTTP error: {he}")
            return None, status

        except requests.RequestException as e:
            status = getattr(getattr(e, 'response', None), 'status_code', None)
            logger.error(f"Gemini batch API request failed: {e}")
            return None, status

        except (KeyError, IndexError) as e:
            logger.error(f"Gemini batch response parse error: {e}")
            return None, None

    result, status = _send_once()
    if not GEMINI_RETRY_ALLOWED:
        return result

    retry_waits = [60, 120, 180]  # seconds for attempts 1..3
    for attempt in range(1, 4):
        if result is not None:
            return result

        if status != 429:
            return None

        if attempt < 3:
            wait = retry_waits[attempt - 1]
            logger.warning(f"Gemini 429 rate limit. Retry {attempt}/3 after {wait}s.")
            time.sleep(wait)
            result, status = _send_once()
            continue

        logger.error("Gemini 429 rate limit — all retries exhausted.")
        return None


# ── Batch Claude API ────────────────────────────────

def _call_claude_batch(user_message: str) -> str:
    """
    Make a single batch call to Anthropic Claude API with all articles.
    
    Docs: https://docs.anthropic.com/en/api/messages
    """
    url = "https://api.anthropic.com/v1/messages"

    system_prompt = _get_system_prompt()
    max_tokens = (MAX_ARTICLES_PER_TOPIC * len(TOPICS) * 75) + 500

    payload = {
        "model": CLAUDE_MODEL,
        "max_tokens": max_tokens,  # Increased to accommodate all summaries
        "system": system_prompt,
        "messages": [
            {"role": "user", "content": user_message}
        ]
    }

    try:
        response = requests.post(
            url,
            headers={
                "x-api-key": CLAUDE_API_KEY,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        return data["content"][0]["text"].strip()

    except (requests.RequestException, KeyError, IndexError) as e:
        logger.error(f"Claude batch API error: {e}")
        return ""


# ── Response Parsing ────────────────────────────────

def _parse_batch_response(response_text: str, num_articles: int) -> list[str]:
    """
    Parse numbered summaries from the LLM batch response.
    
    Extracts summaries in order based on numbered format (1., 2., etc.)
    Each summary should be exactly 3 lines.
    
    Args:
        response_text: The LLM response containing numbered summaries
        num_articles: Expected number of summaries to extract
        
    Returns:
        List of summaries in order, padded with "Summary unavailable." if needed
    """
    import re
    
    if not response_text.strip():
        return ["Summary unavailable." for _ in range(num_articles)]

    # Split on numbered patterns (1., 2., etc.) at line start
    parts = re.split(r'(?m)^\d+\.\s*', response_text)

    summaries = []
    # Skip first element (before first number) and process each article
    for part in parts[1:]:
        if len(summaries) >= num_articles:
            break

        # Extract lines from this section
        lines = [line.strip() for line in part.split('\n') if line.strip()]
        
        # Take first 3 non-empty lines as the summary
        summary = '\n'.join(lines[:3])
        
        if summary:
            summaries.append(summary)

    # Pad with default message if needed
    while len(summaries) < num_articles:
        summaries.append("Summary unavailable.")

    return summaries[:num_articles]


# ── Local test ────────────────────────────────
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    mock_articles = [
        {
            "topic":   "Artificial Intelligence",
            "title":   "Google DeepMind releases new protein folding model",
            "snippet": "DeepMind has released AlphaFold 3, which can predict the structure of all molecules of life with unprecedented accuracy, potentially transforming drug discovery.",
            "summary": None,
            "score":   5.0,
        }
    ]

    result = summarizer_agent(mock_articles)
    print(f"\nSummary:\n{result[0]['summary']}")
