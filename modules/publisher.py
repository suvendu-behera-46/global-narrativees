"""
Instagram Publisher Module
───────────────────────────
Publishes a single-image post to an Instagram Business account
using the Instagram Graph API (v19.0).

Two-step process required by Meta:
  Step 1 – Create a media container  (POST /{ig-user-id}/media)
  Step 2 – Publish the container     (POST /{ig-user-id}/media_publish)
"""

from __future__ import annotations

import logging
import time

import requests

import config

logger = logging.getLogger(__name__)

_BASE_URL = "https://graph.facebook.com/v19.0"
_PUBLISH_DELAY_SECONDS = 5   # small delay between container creation & publish


# ── Step 1 ────────────────────────────────────────────────────────────────────

def _create_media_container(image_url: str, caption: str) -> str:
    """
    Creates an Instagram media container.
    Returns the container ID.
    """
    url = f"{_BASE_URL}/{config.INSTAGRAM_ACCOUNT_ID}/media"
    payload = {
        "image_url": image_url,
        "caption": caption,
        "access_token": config.INSTAGRAM_ACCESS_TOKEN,
    }

    logger.info("Creating Instagram media container…")
    resp = requests.post(url, data=payload, timeout=30)

    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        logger.error("Media container creation failed: %s – %s", exc, resp.text)
        raise

    container_id: str = resp.json()["id"]
    logger.info("Container created: %s", container_id)
    return container_id


# ── Step 2 ────────────────────────────────────────────────────────────────────

def _publish_container(container_id: str) -> str:
    """
    Publishes a previously created media container.
    Returns the published media ID.
    """
    url = f"{_BASE_URL}/{config.INSTAGRAM_ACCOUNT_ID}/media_publish"
    payload = {
        "creation_id": container_id,
        "access_token": config.INSTAGRAM_ACCESS_TOKEN,
    }

    logger.info("Publishing container %s…", container_id)
    resp = requests.post(url, data=payload, timeout=30)

    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        logger.error("Publish failed: %s – %s", exc, resp.text)
        raise

    media_id: str = resp.json()["id"]
    logger.info("Post published successfully. Media ID: %s", media_id)
    return media_id


# ── Public API ────────────────────────────────────────────────────────────────

def publish_post(image_url: str, caption: str, hashtags: str) -> str:
    """
    Full publish pipeline.

    Parameters
    ----------
    image_url : publicly accessible HTTPS URL for the image
    caption   : Instagram caption text
    hashtags  : space-separated hashtag string

    Returns
    -------
    Published Instagram media ID.
    """
    full_caption = f"{caption}\n\n{hashtags}"

    # Instagram caption limit is 2 200 characters
    if len(full_caption) > 2200:
        logger.warning("Caption exceeds 2200 chars, truncating hashtags.")
        available = 2200 - len(caption) - 4   # 4 = "\n\n" + safety margin
        hashtags = hashtags[:max(available, 0)]
        full_caption = f"{caption}\n\n{hashtags}"

    container_id = _create_media_container(image_url, full_caption)
    time.sleep(_PUBLISH_DELAY_SECONDS)
    return _publish_container(container_id)
