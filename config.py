"""
Central configuration — reads from .env file.
All modules import from here instead of reading os.environ directly.

LLM_PROVIDER options  : "groq" (default, free) | "openai" | "claude"
IMAGE_PROVIDER options: "pollinations" (default, free) | "dalle"
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM Provider ─────────────────────────────────────────────────────────────
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq")   # groq | openai | claude

# ── Groq (free default) ──────────────────────────────────────────────────────
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# ── OpenAI / GPT (optional, paid) ────────────────────────────────────────────
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")

# ── Anthropic / Claude (optional, paid) ──────────────────────────────────────
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = os.getenv("CLAUDE_MODEL", "claude-opus-4-5")

# ── Image Provider ───────────────────────────────────────────────────────────
IMAGE_PROVIDER: str = os.getenv("IMAGE_PROVIDER", "pollinations")  # pollinations | dalle
OPENAI_IMAGE_MODEL: str = os.getenv("OPENAI_IMAGE_MODEL", "dall-e-3")

# ── NewsAPI ──────────────────────────────────────────────────────────────────
NEWS_API_KEY: str = os.environ["NEWS_API_KEY"]
NEWS_TOPICS: list[str] = ["artificial intelligence", "war", "global events", "technology"]
NEWS_LANGUAGE: str = "en"
NEWS_PAGE_SIZE: int = 20          # articles to fetch per call

# ── Instagram ────────────────────────────────────────────────────────────────
INSTAGRAM_ACCESS_TOKEN: str = os.environ["INSTAGRAM_ACCESS_TOKEN"]
INSTAGRAM_ACCOUNT_ID: str = os.environ["INSTAGRAM_ACCOUNT_ID"]
META_APP_ID: str = os.getenv("META_APP_ID", "")
META_APP_SECRET: str = os.getenv("META_APP_SECRET", "")
REQUIRE_INSTAGRAM_PUBLISH: bool = os.getenv("REQUIRE_INSTAGRAM_PUBLISH", "true").lower() == "true"

# ── AWS S3 image hosting ─────────────────────────────────────────────────────
AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_S3_BUCKET: str = os.getenv("AWS_S3_BUCKET", "")
AWS_S3_REGION: str = os.getenv("AWS_S3_REGION", "ap-south-1")

# ── Scheduler ────────────────────────────────────────────────────────────────
TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")
MORNING_POST_TIME: str = os.getenv("MORNING_POST_TIME", "10:00")
EVENING_POST_TIME: str = os.getenv("EVENING_POST_TIME", "17:00")

# ── Storage paths ─────────────────────────────────────────────────────────────
STORAGE_DIR: str = os.path.join(os.path.dirname(__file__), "storage")
_default_images_dir = os.path.join(STORAGE_DIR, "images")
IMAGES_DIR: str = os.path.expanduser(os.getenv("IMAGE_OUTPUT_DIR", _default_images_dir))
POSTED_TITLES_FILE: str = os.path.join(STORAGE_DIR, "posted_titles.json")
LOG_DIR: str = os.path.join(os.path.dirname(__file__), "logs")
