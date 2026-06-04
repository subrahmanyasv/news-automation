# Personal News Digest Agent

A sequential multi-step script pipeline along with AI that fetches, filters, summarizes, and delivers a personalized daily news digest to your Gmail inbox.

---

## Architecture

```
Scheduler (cron / Cloud Scheduler)
        ↓
  Fetcher Script       — fetches raw articles from Google News RSS
        ↓
  Filter Script        — removes duplicates, old news, low relevance
        ↓
  Summarizer Script    — summarizes each article via Claude/Gemini API
        ↓
  Composer Script      — builds a clean HTML email digest
        ↓
  Delivery Script      — sends email via Gmail API
```

---

## Project Structure

```
news_agent/
|── scripts/
│   ├── fetcher.py        # Script 1 — fetches raw news
│   ├── filter.py         # Script 2 — filters and ranks articles
│   ├── composer.py       # Script 4 — builds HTML email
│   └── delivery.py       # Script 5 — sends via Gmail API
├── agents/
│   ├── summarizer.py     # Script 3 — summarizes via LLM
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

### 3. Configure environment variables
- Add your email address
- Add your LLM API key (Claude or Gemini)
- Add google app password (For bypassing google OAuth)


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

## Extending This

- Add feedback loop: reply +1/-1 to stories → adjust ranking in `filter.py`
- Add Google Sheets logging for personalization over time
- Add agentic setup for decision making on news selection and source selection.
