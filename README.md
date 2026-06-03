# Personal News Digest Agent

A sequential multi-agent pipeline that fetches, filters, summarizes, and delivers a personalized daily news digest to your Gmail inbox.

---

## Architecture

```
Scheduler (cron / Cloud Scheduler)
        ↓
  Fetcher Agent       — fetches raw articles from Google News RSS
        ↓
  Filter Agent        — removes duplicates, old news, low relevance
        ↓
  Summarizer Agent    — summarizes each article via Claude/Gemini API
        ↓
  Composer Agent      — builds a clean HTML email digest
        ↓
  Delivery Agent      — sends email via Gmail API
```

---

## Project Structure

```
news_agent/
├── agents/
│   ├── fetcher.py        # Agent 1 — fetches raw news
│   ├── filter.py         # Agent 2 — filters and ranks articles
│   ├── summarizer.py     # Agent 3 — summarizes via LLM
│   ├── composer.py       # Agent 4 — builds HTML email
│   └── delivery.py       # Agent 5 — sends via Gmail API
├── templates/
│   └── email.html        # Jinja2 email template
├── config/
│   └── settings.py       # All configuration in one place
├── pipeline.py           # Orchestrator — runs all 5 agents
├── requirements.txt      # All dependencies
└── README.md
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure settings

Edit `config/settings.py`:
- Add your topics
- Add your email address
- Add your LLM API key (Claude or Gemini)

### 3. Set up Gmail API

1. Go to https://console.cloud.google.com
2. Create a new project
3. Enable Gmail API
4. Create OAuth 2.0 credentials (Desktop app)
5. Download credentials JSON → save as `credentials.json` in project root
6. First run will open browser for OAuth consent
7. Token saved as `token.json` for subsequent runs

### 4. Run locally

```bash
python pipeline.py
```

### 5. Automate (Linux/Mac cron)

```bash
# Run at 7AM every day
crontab -e
0 7 * * * cd /path/to/news_agent && python pipeline.py
```

### 6. Deploy to Google Cloud Functions (optional)

```bash
gcloud functions deploy news_digest \
  --runtime python312 \
  --trigger-http \
  --entry-point run_pipeline
```

---

## LLM Options

| Provider | Model | Free Tier |
|---|---|---|
| Google Gemini | gemini-1.5-flash | 1M tokens/day free |
| Anthropic Claude | claude-haiku | Limited free tier |

Gemini recommended for zero cost. Set `LLM_PROVIDER = "gemini"` in settings.

---

## Extending This

- Add more topics in `settings.py`
- Add more RSS sources in `fetcher.py`
- Add feedback loop: reply +1/-1 to stories → adjust ranking in `filter.py`
- Add Google Sheets logging for personalization over time
