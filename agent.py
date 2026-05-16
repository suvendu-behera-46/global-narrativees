"""
Agent Orchestrator
───────────────────
Central pipeline that wires every module together for one post cycle.

Called by the scheduler (main.py) with a PostSession describing
which time window to cover.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import config
from modules.content_engine import run_content_pipeline
from modules.image_generator import generate_and_upload_image
from modules.news_collector import collect_news, mark_titles_as_posted
from modules.publisher import publish_post
from modules.safety_filter import check_and_sanitise

logger = logging.getLogger(__name__)


# ── Data structures ───────────────────────────────────────────────────────────

@dataclass
class PostSession:
    """Describes a single posting session (morning or evening)."""
    label: str              # "morning" | "evening"
    from_dt: datetime       # inclusive start of news window (UTC)
    to_dt: datetime         # inclusive end of news window (UTC)


@dataclass
class PostResult:
    """Captures the full output of one run for logging."""
    session_label: str
    success: bool
    media_id: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    image_url: Optional[str] = None
    summary: Optional[str] = None
    error: Optional[str] = None
    source_titles: list[str] = field(default_factory=list)


# ── Logging helper ────────────────────────────────────────────────────────────

def _save_run_log(result: PostResult) -> None:
    """Appends the result JSON to logs/runs.jsonl for audit / replay."""
    os.makedirs(config.LOG_DIR, exist_ok=True)
    log_path = os.path.join(config.LOG_DIR, "runs.jsonl")
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session": result.session_label,
        "success": result.success,
        "media_id": result.media_id,
        "error": result.error,
        "source_titles": result.source_titles,
        "summary": result.summary,
    }
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


# ── Main pipeline ─────────────────────────────────────────────────────────────

def run_post_pipeline(session: PostSession) -> PostResult:
    """
    Executes the full 7-step pipeline for one session:

      1. Collect news
      2. Filter & summarise (LLM)
      3. Generate caption + hashtags + image prompt (LLM)
      4. Safety filter
      5. Generate image (DALL-E → S3)
      6. Publish to Instagram
      7. Mark articles as posted (deduplication)
    """
    result = PostResult(session_label=session.label, success=False)
    logger.info("=== Starting %s post pipeline ===", session.label.upper())

    try:
        # ── Step 1: Collect news ────────────────────────────────────────────
        articles = collect_news(session.from_dt, session.to_dt)
        if not articles:
            raise ValueError("No fresh articles found for this time window.")

        result.source_titles = [a["title"] for a in articles]

        # ── Steps 2–3: AI content pipeline ──────────────────────────────────
        content = run_content_pipeline(articles)
        result.summary = content["summary"]

        # ── Step 4: Safety filter ────────────────────────────────────────────
        safe = check_and_sanitise(content["caption"], content["image_prompt"])
        caption = safe["caption"]
        image_prompt = safe["image_prompt"]
        result.caption = caption

        # ── Step 5: Generate image ────────────────────────────────────────────
        image_path = generate_and_upload_image(image_prompt, session.label)
        result.image_url = image_path

        # ── Step 6: Publish ───────────────────────────────────────────────────
        hashtags = content["hashtags"]
        result.hashtags = hashtags
        media_id = None

        if image_path.startswith("http"):
            # Public URL available (e.g. after S3 integration) → publish
            try:
                media_id = publish_post(image_path, caption, hashtags)
                result.media_id = media_id
            except Exception as exc:
                logger.exception("Instagram publish failed: %s", exc)
                if config.REQUIRE_INSTAGRAM_PUBLISH:
                    raise
        else:
            # Local file — skip Instagram publish until S3 is configured
            logger.info(
                "Image stored locally at %s — Instagram publish skipped "
                "(configure S3 to enable publishing).",
                image_path,
            )
            result.media_id = None

        # ── Step 7: Mark articles as posted ──────────────────────────────────
        mark_titles_as_posted(result.source_titles)

        result.success = True
        if media_id:
            logger.info("=== %s post published successfully. Media ID: %s ===",
                        session.label.upper(), media_id)
        else:
            logger.info("=== %s pipeline completed without Instagram publish ===",
                        session.label.upper())

    except Exception as exc:
        result.error = str(exc)
        logger.exception("Pipeline failed for %s session: %s", session.label, exc)

    finally:
        _save_run_log(result)

    return result
