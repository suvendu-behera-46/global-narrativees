"""
Safety Filter Module
─────────────────────
Checks generated caption + image prompt against Meta content
policies before publishing.  If unsafe content is detected the
LLM rewrites the offending text automatically.

Uses the same LLM_PROVIDER as content_engine (groq / openai / claude).
"""

from __future__ import annotations

import json
import logging
from typing import TypedDict

import config

logger = logging.getLogger(__name__)

# Reuse the same provider client as content_engine to avoid double-initialisation
from modules.content_engine import _llm_client, _LLM_PROVIDER


# ── Types ─────────────────────────────────────────────────────────────────────

class SafetyResult(TypedDict):
    safe: bool
    caption: str
    image_prompt: str
    reason: str   # populated when unsafe content was found and rewritten


# ── Prompts ───────────────────────────────────────────────────────────────────

_SAFETY_SYSTEM = """
You are a content moderation assistant for an Instagram page.

Review the provided content against these rules:
- No graphic violence or war imagery descriptions
- No hate speech, discrimination, or targeted harassment
- No verifiable misinformation or fabricated quotes
- No explicit or adult content
- Comply with Meta's Community Standards

RESPONSE FORMAT (strict JSON, no markdown fence):
{
  "safe": true | false,
  "reason": "brief explanation if unsafe, else empty string",
  "rewritten_caption": "safe version of caption (same if already safe)",
  "rewritten_image_prompt": "safe version of image prompt (same if already safe)"
}
"""


# ── Provider-specific JSON chat ───────────────────────────────────────────────

def _chat_json(system: str, user: str) -> str:
    """
    Like content_engine._chat() but requests JSON output.
    OpenAI and Groq support response_format directly;
    Claude receives an extra instruction in the system prompt.
    """
    if _LLM_PROVIDER == "openai":
        response = _llm_client.chat.completions.create(
            model=config.OPENAI_MODEL,
            temperature=0.1,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system.strip()},
                {"role": "user", "content": user.strip()},
            ],
        )
        return response.choices[0].message.content.strip()

    if _LLM_PROVIDER == "claude":
        response = _llm_client.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=1024,
            temperature=0.1,
            system=system.strip() + "\n\nRespond with valid JSON only — no markdown fences or extra text.",
            messages=[{"role": "user", "content": user.strip()}],
        )
        return response.content[0].text.strip()

    # Groq (default / free) — supports json_object for llama models
    response = _llm_client.chat.completions.create(
        model=config.GROQ_MODEL,
        temperature=0.1,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system.strip()},
            {"role": "user", "content": user.strip()},
        ],
    )
    return response.choices[0].message.content.strip()


# ── Core logic ────────────────────────────────────────────────────────────────

def check_and_sanitise(caption: str, image_prompt: str) -> SafetyResult:
    """
    Runs the safety filter on caption + image_prompt.

    Always returns a SafetyResult.  If the content was flagged the
    returned caption/image_prompt are the LLM-rewritten safe versions.
    """
    user_content = (
        f"CAPTION:\n{caption}\n\n"
        f"IMAGE PROMPT:\n{image_prompt}"
    )

    logger.info("Running safety filter… (provider: %s)", _LLM_PROVIDER)
    raw = _chat_json(_SAFETY_SYSTEM, user_content)

    # Strip any accidental markdown fences before parsing
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        data: dict = json.loads(raw)
    except json.JSONDecodeError:
        logger.error("Safety filter returned non-JSON: %s", raw)
        # Fail-safe: pass through unchanged, flag as potentially unsafe
        return SafetyResult(
            safe=False,
            caption=caption,
            image_prompt=image_prompt,
            reason="Safety filter parse error — manual review required.",
        )

    is_safe: bool = bool(data.get("safe", False))
    reason: str = data.get("reason", "")
    safe_caption: str = data.get("rewritten_caption", caption)
    safe_prompt: str = data.get("rewritten_image_prompt", image_prompt)

    if not is_safe:
        logger.warning("Unsafe content detected: %s — content has been rewritten.", reason)
    else:
        logger.info("Content passed safety filter.")

    return SafetyResult(
        safe=is_safe,
        caption=safe_caption,
        image_prompt=safe_prompt,
        reason=reason,
    )
