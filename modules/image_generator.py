"""
Image Generator Module
───────────────────────
Generates an image and stores it in a local folder path from config.

IMAGE_PROVIDER options (set in .env):
  "pollinations" — Pollinations.ai  (free, no API key required, default)
  "dalle"        — DALL-E 3 via OpenAI API (paid)

Images are saved locally for now.  S3 upload is preserved as a helper
and will be wired in once AWS credentials are configured.
"""

from __future__ import annotations

import logging
import os
import urllib.parse
import uuid
from datetime import datetime, timezone

import requests

import config

logger = logging.getLogger(__name__)

os.makedirs(config.IMAGES_DIR, exist_ok=True)


def _s3_configured() -> bool:
    """Returns True when enough AWS settings exist to upload publicly."""
    return all(
        [
            config.AWS_ACCESS_KEY_ID,
            config.AWS_SECRET_ACCESS_KEY,
            config.AWS_S3_BUCKET,
            config.AWS_S3_REGION,
        ]
    )


# ── Filename helper ──────────────────────────────────────────────────────────

def _local_image_path(session_label: str = "") -> str:
    """Returns a unique path inside the configured image output directory."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    uid = uuid.uuid4().hex[:6]
    prefix = f"{session_label}_" if session_label else ""
    return os.path.join(config.IMAGES_DIR, f"{prefix}{timestamp}_{uid}.png")


# ── Pollinations.ai (free, no API key) ───────────────────────────────────────

def _generate_with_pollinations(prompt: str, dest_path: str) -> str:
    """
    Calls Pollinations.ai and saves the image to dest_path.
    Returns the public Pollinations URL when S3 is not configured, so the
    image can still be published to Instagram.
    """
    encoded = urllib.parse.quote(prompt, safe="")
    url = (
        f"https://image.pollinations.ai/prompt/{encoded}"
        "?width=1024&height=1024&model=flux&nologo=true&enhance=true"
    )
    logger.info("Generating image with Pollinations.ai…")
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()

    with open(dest_path, "wb") as fh:
        fh.write(resp.content)
    logger.info("Pollinations image saved: %s", dest_path)
    return url


# ── DALL-E 3 (OpenAI, paid) ───────────────────────────────────────────────────

def _generate_with_dalle(prompt: str, dest_path: str) -> str:
    """
    Calls DALL-E 3, downloads the image, and saves it to dest_path.
    Returns the local file path. A public URL still requires S3.
    Note: OpenAI URLs expire after ~1 hour — always download immediately.
    """
    from openai import OpenAI
    if not config.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY is not set. Switch IMAGE_PROVIDER=pollinations for free usage.")
    client = OpenAI(api_key=config.OPENAI_API_KEY)

    logger.info("Generating image with DALL-E 3…")
    response = client.images.generate(
        model=config.OPENAI_IMAGE_MODEL,
        prompt=prompt,
        n=1,
        size="1024x1024",
        quality="standard",
        response_format="url",
    )
    dalle_url: str = response.data[0].url
    logger.debug("DALL-E returned URL: %s", dalle_url)

    resp = requests.get(dalle_url, timeout=60)
    resp.raise_for_status()

    with open(dest_path, "wb") as fh:
        fh.write(resp.content)
    logger.info("DALL-E image saved: %s", dest_path)
    return dest_path


# ── S3 upload (wired in once AWS credentials are ready) ───────────────────────
# TODO: call _upload_to_s3(local_path) from generate_and_store_image and
#       return the public URL instead of the local path.

def _upload_to_s3(local_path: str) -> str:
    """
    Uploads the local image to S3 with public-read ACL.
    Returns the public HTTPS URL.
    """
    import boto3

    s3 = boto3.client(
        "s3",
        region_name=config.AWS_S3_REGION,
        aws_access_key_id=config.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=config.AWS_SECRET_ACCESS_KEY,
    )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    key = f"instagram/posts/{timestamp}_{unique_id}.png"

    logger.info("Uploading image to S3: s3://%s/%s", config.AWS_S3_BUCKET, key)

    s3.upload_file(
        local_path,
        config.AWS_S3_BUCKET,
        key,
        ExtraArgs={
            "ContentType": "image/png",
            "ACL": "public-read",
        },
    )

    url = f"https://{config.AWS_S3_BUCKET}.s3.{config.AWS_S3_REGION}.amazonaws.com/{key}"
    logger.info("Image publicly available at: %s", url)
    return url


# ── Public API ────────────────────────────────────────────────────────────────

def generate_and_store_image(prompt: str, session_label: str = "") -> str:
    """
    Generates an image and saves it to the configured local output path.
    Returns the local file path.

    When S3 is configured later, call _upload_to_s3(local_path) here
    and return the resulting public URL instead.
    """
    dest = _local_image_path(session_label)
    provider = config.IMAGE_PROVIDER

    if provider == "dalle":
        local_path = _generate_with_dalle(prompt, dest)
    else:
        # "pollinations" — free default
        local_path = _generate_with_pollinations(prompt, dest)

    if _s3_configured():
        return _upload_to_s3(local_path)

    return local_path


# Keep the old name as an alias so existing call-sites keep working
generate_and_upload_image = generate_and_store_image
