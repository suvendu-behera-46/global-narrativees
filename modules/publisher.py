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

import hmac
import logging
import time
from hashlib import sha256

import requests

import config

logger = logging.getLogger(__name__)

_BASE_URL = "https://graph.facebook.com/v19.0"
_PUBLISH_DELAY_SECONDS = 5   # small delay between container creation & publish


def _auth_payload() -> dict[str, str]:
    """
    Returns auth payload with access_token and optional appsecret_proof.
    appsecret_proof improves Meta API auth reliability/security when
    META_APP_SECRET is available.
    """
    payload = {"access_token": config.INSTAGRAM_ACCESS_TOKEN}
    if config.META_APP_SECRET:
        proof = hmac.new(
            config.META_APP_SECRET.encode("utf-8"),
            config.INSTAGRAM_ACCESS_TOKEN.encode("utf-8"),
            digestmod=sha256,
        ).hexdigest()
        payload["appsecret_proof"] = proof
    return payload


def _preflight_validate_token() -> None:
    """
    Optional token validation against Meta Graph API.
    Runs only when META_APP_ID and META_APP_SECRET are configured.
    """
    if not (config.META_APP_ID and config.META_APP_SECRET):
        return

    url = f"{_BASE_URL}/debug_token"
    params = {
        "input_token": config.INSTAGRAM_ACCESS_TOKEN,
        "access_token": f"{config.META_APP_ID}|{config.META_APP_SECRET}",
    }

    resp = requests.get(url, params=params, timeout=20)
    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        logger.error("Token preflight failed: %s - %s", exc, resp.text)
        raise

    data = (resp.json() or {}).get("data", {})
    if not data.get("is_valid", False):
        raise ValueError("INSTAGRAM_ACCESS_TOKEN is invalid for the configured Meta app.")

    token_app_id = str(data.get("app_id", ""))
    if token_app_id and token_app_id != str(config.META_APP_ID):
        raise ValueError(
            "INSTAGRAM_ACCESS_TOKEN belongs to a different app. "
            "Generate token from the configured META_APP_ID."
        )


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
    }
    payload.update(_auth_payload())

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
    }
    payload.update(_auth_payload())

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
    _preflight_validate_token()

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
