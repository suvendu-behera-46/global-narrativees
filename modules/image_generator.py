"""
Image Generator Module
───────────────────────
1. Calls DALL-E 3 with the provided prompt.
2. Downloads the generated image to a temp file.
3. Uploads it to AWS S3 so Instagram gets a public HTTPS URL.
"""

from __future__ import annotations

import logging
import os
import tempfile
import uuid
from datetime import datetime, timezone

import boto3
import requests
from openai import OpenAI

import config

logger = logging.getLogger(__name__)
_client = OpenAI(api_key=config.OPENAI_API_KEY)


# ── DALL-E generation ─────────────────────────────────────────────────────────

def _generate_with_dalle(prompt: str) -> str:
    """
    Calls DALL-E 3 and returns the temporary image URL provided by OpenAI.
    Note: OpenAI URLs expire after ~1 hour — always download immediately.
    """
    logger.info("Generating image with DALL-E 3…")
    response = _client.images.generate(
        model=config.OPENAI_IMAGE_MODEL,
        prompt=prompt,
        n=1,
        size="1024x1024",
        quality="standard",
        response_format="url",
    )
    url: str = response.data[0].url
    logger.debug("DALL-E returned URL: %s", url)
    return url


# ── Download helper ───────────────────────────────────────────────────────────

def _download_image(url: str) -> str:
    """Downloads image to a temp file and returns the local path."""
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()

    suffix = ".png"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(resp.content)
    tmp.close()
    logger.debug("Image saved locally: %s", tmp.name)
    return tmp.name


# ── S3 upload ─────────────────────────────────────────────────────────────────

def _upload_to_s3(local_path: str) -> str:
    """
    Uploads the local image to S3 with public-read ACL.
    Returns the public HTTPS URL.
    """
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

def generate_and_upload_image(prompt: str) -> str:
    """
    Full pipeline: generate → download → upload to S3.
    Returns the public image URL ready for the Instagram API.
    """
    dalle_url = _generate_with_dalle(prompt)
    local_path = _download_image(dalle_url)

    try:
        public_url = _upload_to_s3(local_path)
    finally:
        # Always clean up temp file
        os.unlink(local_path)

    return public_url
