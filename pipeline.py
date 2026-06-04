# ─────────────────────────────────────────────
#  PIPELINE — Orchestrator
#
#  Runs all 5 agents sequentially.
#  This is the single entry point — triggered by
#  cron job locally or Cloud Scheduler on GCP.
# ─────────────────────────────────────────────

import logging
import asyncio
import sys
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
import os
from datetime import datetime

# Set up logging handlers with explicit UTF-8 encoding to avoid
# Windows console 'charmap' encoding errors for characters like → ❌ ─
stream_handler = logging.StreamHandler(sys.stdout)
stream_handler.setLevel(logging.INFO)
stream_handler.encoding = 'utf-8'

file_handler = logging.FileHandler("pipeline.log", mode="a", encoding='utf-8')
file_handler.setLevel(logging.INFO)

formatter = logging.Formatter(
    "%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
stream_handler.setFormatter(formatter)
file_handler.setFormatter(formatter)

logging.basicConfig(level=logging.INFO, handlers=[stream_handler, file_handler])
logger = logging.getLogger("pipeline")

# Import agents and scripts.
from scripts.fetcher    import fetcher_agent
from scripts.filter     import filter_agent
from agents.summarizer import summarizer_agent
from scripts.composer   import composer_agent
from scripts.delivery   import delivery_agent

# Import config
from config.settings import TOPICS


def run_pipeline():
    """
    Runs the full news digest pipeline.
    Sequential chain: Fetch → Filter → Summarize → Compose → Deliver
    """
    start_time = datetime.now()
    logger.info("=" * 60)
    logger.info(f"Pipeline started at {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Topics: {TOPICS}")
    logger.info("=" * 60)

    try:
        # ── Agent 1: Fetch ────────────────────
        logger.info("\n[1/5] Running Fetcher Agent...")
        raw_articles =  asyncio.run(fetcher_agent(TOPICS))

        if not raw_articles:
            logger.warning("Fetcher returned no articles. Aborting pipeline.")
            return False

        # ── Agent 2: Filter ───────────────────
        logger.info("\n[2/5] Running Filter Agent...")
        filtered_articles = filter_agent(raw_articles)

        if not filtered_articles:
            logger.warning("Filter Agent removed all articles. Aborting pipeline.")
            return False

        # ── Agent 3: Summarize ────────────────
        logger.info("\n[3/5] Running Summarizer Agent...")
        summarized_articles = summarizer_agent(filtered_articles)

        # ── Agent 4: Compose ──────────────────
        logger.info("\n[4/5] Running Composer Agent...")
        email_html = composer_agent(summarized_articles)

        # ── Agent 5: Deliver ──────────────────
        logger.info("\n[5/5] Running Delivery Agent...")
        success = delivery_agent(email_html)

        # ── Done ──────────────────────────────
        elapsed = (datetime.now() - start_time).total_seconds()
        if success:
            logger.info(f"\n✅ Pipeline complete in {elapsed:.1f}s — digest sent!")
        else:
            logger.error(f"\n❌ Pipeline finished but email delivery failed.")

        _log_run_summary(raw_articles, filtered_articles, success, elapsed)
        return success

    except Exception as e:
        logger.error(f"\n❌ Pipeline crashed: {e}", exc_info=True)
        return False


def _log_run_summary(raw, filtered, success, elapsed):
    """Print a clean summary at the end of each run."""
    logger.info("\n" + "─" * 40)
    logger.info("RUN SUMMARY")
    logger.info("─" * 40)
    logger.info(f"  Raw articles fetched : {len(raw)}")
    logger.info(f"  After filtering      : {len(filtered)}")
    logger.info(f"  Email sent           : {'Yes' if success else 'No'}")
    logger.info(f"  Total time           : {elapsed:.1f}s")
    logger.info("─" * 40)


# ── Entry point ───────────────────────────────

if __name__ == "__main__":
   run_pipeline()
