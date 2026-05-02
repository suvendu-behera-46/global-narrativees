# AI Instagram Auto-Posting Agent

An automated AI agent that posts twice daily to Instagram with AI-generated
captions, hashtags, and DALL-E images based on real-time news.

---

## Architecture

```
main.py  ←  scheduler (10 AM / 5 PM IST)
  └── agent.py  ←  orchestrator pipeline
        ├── modules/news_collector.py   ← NewsAPI + deduplication
        ├── modules/content_engine.py   ← OpenAI LLM (filter → summarise → caption → hashtags → image prompt)
        ├── modules/safety_filter.py    ← OpenAI content moderation
        ├── modules/image_generator.py  ← DALL-E 3 → S3 upload
        └── modules/publisher.py        ← Instagram Graph API
```

### Post Windows
| Session | Time | Covers |
|---------|------|--------|
| Morning | 10:00 AM IST | Previous 5 PM → Today 10 AM |
| Evening | 05:00 PM IST | Today 10 AM → Today 5 PM |

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env with your API keys
```

You need:
- **OpenAI API key** — for GPT-4o (content) + DALL-E 3 (image)
- **NewsAPI key** — free tier at https://newsapi.org
- **Instagram Graph API** — Business/Creator account + Meta developer app
- **AWS S3 bucket** — public-read bucket for image hosting

### 3. Run the scheduler daemon
```bash
python main.py
```

### 4. Test a single run immediately
```bash
# Morning post (no wait for schedule)
python main.py --run-now morning

# Evening post
python main.py --run-now evening
```

---

## Instagram Graph API Setup

1. Go to [developers.facebook.com](https://developers.facebook.com)
2. Create an app → Add **Instagram Graph API** product
3. Connect your **Instagram Business / Creator** account
4. Generate a **long-lived access token** (expires every 60 days — automate refresh)
5. Get your **Instagram Account ID** from the API: `GET /me?fields=id,name`

---

## Project Structure

```
global-narrativees/
├── main.py                 # Entry point + scheduler
├── agent.py                # Orchestrator pipeline
├── config.py               # Central config from .env
├── requirements.txt
├── .env.example
├── modules/
│   ├── __init__.py
│   ├── news_collector.py   # NewsAPI + dedup
│   ├── content_engine.py   # All LLM prompts
│   ├── safety_filter.py    # Content moderation
│   ├── image_generator.py  # DALL-E + S3
│   └── publisher.py        # Instagram Graph API
├── storage/
│   └── posted_titles.json  # Deduplication store
└── logs/
    ├── agent.log           # Runtime logs
    └── runs.jsonl          # Per-run audit log (JSON lines)
```

---

## Prompt Library (inside `content_engine.py`)

| # | Prompt | Purpose |
|---|--------|---------|
| 1 | News Filter | Select top 3-5 most relevant articles |
| 2 | Summarisation | 100-120 word factual summary |
| 3 | Caption | Engaging Instagram caption with hook |
| 4 | Hashtags | 10-15 mixed trending + niche tags |
| 5 | Image Prompt | Cinematic DALL-E visual prompt |
| 6 | Safety Filter | Content moderation + auto-rewrite |

---

## Environment Variables Reference

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI secret key |
| `OPENAI_MODEL` | Model name (default: `gpt-4o`) |
| `OPENAI_IMAGE_MODEL` | Image model (default: `dall-e-3`) |
| `NEWS_API_KEY` | NewsAPI.org key |
| `INSTAGRAM_ACCESS_TOKEN` | Long-lived IG Graph API token |
| `INSTAGRAM_ACCOUNT_ID` | IG Business Account ID |
| `AWS_ACCESS_KEY_ID` | AWS key for S3 uploads |
| `AWS_SECRET_ACCESS_KEY` | AWS secret for S3 uploads |
| `AWS_S3_BUCKET` | S3 bucket name (public-read) |
| `AWS_S3_REGION` | S3 region (default: `ap-south-1`) |
| `TIMEZONE` | Scheduler timezone (default: `Asia/Kolkata`) |
| `MORNING_POST_TIME` | 24h time string (default: `10:00`) |
| `EVENING_POST_TIME` | 24h time string (default: `17:00`) |

---

## Logs & Audit

- `logs/agent.log` — human-readable runtime log
- `logs/runs.jsonl` — one JSON object per run with timestamp, success flag,
  media ID, source titles, and full summary for traceability

---

## Advanced: Multi-Agent Upgrade

The code is already structured as independent agents.
To evolve into a full multi-agent system:

1. **Collector Agent** → `modules/news_collector.py`
2. **Analyst Agent** → `modules/content_engine.py` (filter + summarise)
3. **Creator Agent** → `modules/content_engine.py` (caption + hashtags)
4. **Designer Agent** → `modules/image_generator.py`
5. **Publisher Agent** → `modules/publisher.py`

Each module has a clean API — wrap each in an async task queue
(Celery / asyncio) to run them as independent services.
