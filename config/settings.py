# ─────────────────────────────────────────────
#  NEWS AGENT — Configuration
# ─────────────────────────────────────────────

# ── Topics ────────────────────────────────────
TOPICS = [
    "Artificial Intelligence technology",
    "Science discoveries",
    "India finance markets economy",
]

# ── Filtering ─────────────────────────────────
MAX_ARTICLES_PER_TOPIC = 6          # Top N articles to keep per topic
MAX_ARTICLE_AGE_HOURS  = 24         # Drop articles older than this

# ── LLM ───────────────────────────────────────
LLM_PROVIDER = "gemini"

GEMINI_MODEL   = "gemini-2.5-flash"
GEMINI_RETRY_ALLOWED = False  

CLAUDE_MODEL   = "claude-haiku-4-5-20251001"


EMAIL_SUBJECT   = "☀️ My Morning News Digest"

# ── Logging ───────────────────────────────────
LOG_TO_SHEETS  = False      # Set True after setting up Google Sheets
SHEETS_ID      = ""         # Your Google Sheet ID (from URL)
