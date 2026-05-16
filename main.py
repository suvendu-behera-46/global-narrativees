"""
Scheduler — Entry Point
────────────────────────
Runs as a long-lived process.
Fires the posting agent at 10 AM and 5 PM in the configured timezone (IST by default).

Usage:
    python main.py

To run once immediately (for testing):
    python main.py --run-now morning
    python main.py --run-now evening
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta

import pytz
import schedule
import time

import config
from agent import PostSession, run_post_pipeline

# ── Logging setup ─────────────────────────────────────────────────────────────
import os

os.makedirs(config.LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(os.path.join(config.LOG_DIR, "agent.log"), encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

TZ = pytz.timezone(config.TIMEZONE)


# ── Session builders ──────────────────────────────────────────────────────────

def _now_utc() -> datetime:
    return datetime.now(pytz.utc)


def build_now_session() -> PostSession:
    """
    Rolling 24-hour window ending right now.
    Used for --run-now and the immediate startup run so the agent
    always finds recent articles regardless of time of day.
    """
    now_utc = datetime.now(pytz.utc)
    return PostSession(label="now", from_dt=now_utc - timedelta(hours=24), to_dt=now_utc)


def build_morning_session() -> PostSession:
    """
    Morning (10 AM) — covers previous 5 PM → today 10 AM.
    'What happened overnight'
    """
    now = datetime.now(TZ)
    to_dt = now.replace(hour=10, minute=0, second=0, microsecond=0).astimezone(pytz.utc)
    from_dt = (to_dt - timedelta(hours=17))   # previous day 5 PM
    return PostSession(label="morning", from_dt=from_dt, to_dt=to_dt)


def build_evening_session() -> PostSession:
    """
    Evening (5 PM) — covers today 10 AM → today 5 PM.
    'Day summary / trending updates'
    """
    now = datetime.now(TZ)
    to_dt = now.replace(hour=17, minute=0, second=0, microsecond=0).astimezone(pytz.utc)
    from_dt = now.replace(hour=10, minute=0, second=0, microsecond=0).astimezone(pytz.utc)
    return PostSession(label="evening", from_dt=from_dt, to_dt=to_dt)


# ── Scheduled jobs ────────────────────────────────────────────────────────────

def now_job() -> None:
    logger.info("Running immediate post (startup / on-demand)")
    session = build_now_session()
    result = run_post_pipeline(session)
    if not result.success:
        logger.error("Immediate post FAILED: %s", result.error)


def morning_job() -> None:
    logger.info("Scheduler triggered: MORNING post")
    session = build_morning_session()
    result = run_post_pipeline(session)
    if not result.success:
        logger.error("Morning post FAILED: %s", result.error)


def evening_job() -> None:
    logger.info("Scheduler triggered: EVENING post")
    session = build_evening_session()
    result = run_post_pipeline(session)
    if not result.success:
        logger.error("Evening post FAILED: %s", result.error)


# ── Schedule registration ─────────────────────────────────────────────────────

def register_schedules() -> None:
    morning_time = config.MORNING_POST_TIME   # e.g. "10:00"
    evening_time = config.EVENING_POST_TIME   # e.g. "17:00"

    schedule.every().day.at(morning_time).do(morning_job)
    schedule.every().day.at(evening_time).do(evening_job)

    logger.info(
        "Schedules registered — morning: %s, evening: %s  (timezone: %s)",
        morning_time, evening_time, config.TIMEZONE,
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AI Instagram Auto-Posting Agent")
    parser.add_argument(
        "--run-now",
        choices=["morning", "evening"],
        help="Run one session immediately (for testing) then exit.",
    )
    return parser.parse_args()


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    args = _parse_args()

    if args.run_now:
        logger.info("Manual run requested: %s — using rolling 24-hour window", args.run_now)
        session = build_now_session()
        result = run_post_pipeline(session)
        status = "SUCCESS" if result.success else f"FAILED — {result.error}"
        logger.info("Manual run complete: %s", status)
        sys.exit(0 if result.success else 1)

    # Normal daemon mode
    register_schedules()

    # Run one post immediately on startup instead of waiting for the first scheduled time
    logger.info("Running initial post on startup…")
    now_job()

    logger.info("Agent running. Waiting for scheduled times…")

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
