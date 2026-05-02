"""
Central configuration — reads from .env file.
All modules import from here instead of reading os.environ directly.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── OpenAI ──────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.environ["OPENAI_API_KEY"]
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_IMAGE_MODEL: str = os.getenv("OPENAI_IMAGE_MODEL", "dall-e-3")

# ── NewsAPI ──────────────────────────────────────────────────────────────────
NEWS_API_KEY: str = os.environ["NEWS_API_KEY"]
NEWS_TOPICS: list[str] = ["artificial intelligence", "war", "global events", "technology"]
NEWS_LANGUAGE: str = "en"
NEWS_PAGE_SIZE: int = 20          # articles to fetch per call

# ── Instagram ────────────────────────────────────────────────────────────────
INSTAGRAM_ACCESS_TOKEN: str = os.environ["INSTAGRAM_ACCESS_TOKEN"]
INSTAGRAM_ACCOUNT_ID: str = os.environ["INSTAGRAM_ACCOUNT_ID"]

# ── AWS S3 image hosting ─────────────────────────────────────────────────────
AWS_ACCESS_KEY_ID: str = os.environ["AWS_ACCESS_KEY_ID"]
AWS_SECRET_ACCESS_KEY: str = os.environ["AWS_SECRET_ACCESS_KEY"]
AWS_S3_BUCKET: str = os.environ["AWS_S3_BUCKET"]
AWS_S3_REGION: str = os.getenv("AWS_S3_REGION", "ap-south-1")

# ── Scheduler ────────────────────────────────────────────────────────────────
TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")
MORNING_POST_TIME: str = os.getenv("MORNING_POST_TIME", "10:00")
EVENING_POST_TIME: str = os.getenv("EVENING_POST_TIME", "17:00")

# ── Storage paths ─────────────────────────────────────────────────────────────
STORAGE_DIR: str = os.path.join(os.path.dirname(__file__), "storage")
POSTED_TITLES_FILE: str = os.path.join(STORAGE_DIR, "posted_titles.json")
LOG_DIR: str = os.path.join(os.path.dirname(__file__), "logs")
