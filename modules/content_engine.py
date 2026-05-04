"""
AI Content Engine
──────────────────
Wraps LLM calls for every prompt in the pipeline:
  1. News filtering
  2. News summarisation
  3. Caption generation
  4. Hashtag generation
  5. Image-prompt generation

Provider is selected via config.LLM_PROVIDER:
  "groq"   — Llama 3 on Groq (free, default)
  "openai" — GPT-4o via OpenAI API
  "claude" — Claude via Anthropic API
"""

from __future__ import annotations

import logging
from typing import Any

import config

logger = logging.getLogger(__name__)


# ── Provider clients (lazy, initialised only for the chosen provider) ─────────

def _make_openai_client():
    from openai import OpenAI
    if not config.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY is not set. Add it to .env or switch LLM_PROVIDER.")
    return OpenAI(api_key=config.OPENAI_API_KEY)


def _make_groq_client():
    from groq import Groq
    if not config.GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set. Add it to .env — sign up free at console.groq.com")
    return Groq(api_key=config.GROQ_API_KEY)


def _make_anthropic_client():
    import anthropic
    if not config.ANTHROPIC_API_KEY:
        raise ValueError("ANTHROPIC_API_KEY is not set. Add it to .env or switch LLM_PROVIDER.")
    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


# Single client instance for the selected provider
_LLM_PROVIDER = config.LLM_PROVIDER

if _LLM_PROVIDER == "openai":
    _llm_client = _make_openai_client()
elif _LLM_PROVIDER == "claude":
    _llm_client = _make_anthropic_client()
else:  # "groq" — free default
    _llm_client = _make_groq_client()


# ── Low-level helper ──────────────────────────────────────────────────────────

def _chat(system: str, user: str, temperature: float = 0.7) -> str:
    """Send a chat completion request and return the assistant's text."""
    if _LLM_PROVIDER == "openai":
        response = _llm_client.chat.completions.create(
            model=config.OPENAI_MODEL,
            temperature=temperature,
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
            temperature=temperature,
            system=system.strip(),
            messages=[{"role": "user", "content": user.strip()}],
        )
        return response.content[0].text.strip()

    # Groq (default / free)
    response = _llm_client.chat.completions.create(
        model=config.GROQ_MODEL,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system.strip()},
            {"role": "user", "content": user.strip()},
        ],
    )
    return response.choices[0].message.content.strip()


# ── Prompt 1: News Filtering ─────────────────────────────────────────────────

_FILTER_SYSTEM = """
You are a news filtering assistant.

From the following list of articles:
- Select top 3–5 most relevant
- Prioritize:
  - Artificial Intelligence
  - Global conflicts
  - Major world events
- Remove duplicate or low-quality content

Return only clean structured summaries as a numbered list.
Each item: Title | Source | One-sentence summary.
"""


def filter_news(articles: list[dict[str, str]]) -> str:
    """
    Takes raw article dicts and returns an LLM-filtered
    structured string ready for the summarisation step.
    """
    if not articles:
        return ""

    # Build a compact news block
    news_block = "\n\n".join(
        f"[{i+1}] {a['title']}\nSource: {a['source']}\n{a['description']}"
        for i, a in enumerate(articles[:30])   # cap to avoid token overflow
    )

    logger.info("Filtering %d articles via LLM…", min(len(articles), 30))
    return _chat(_FILTER_SYSTEM, f"Articles:\n{news_block}", temperature=0.3)


# ── Prompt 2: News Summarisation ─────────────────────────────────────────────

_SUMMARISE_SYSTEM = """
You are a professional news analyst.

Summarize the following news into a short, clear, and engaging format.

Rules:
- Max 100–120 words
- Cover key highlights only
- Keep it factual and neutral
- Avoid complex language
"""


def summarise_news(filtered_news: str) -> str:
    """Returns a tight 100-120 word summary of the filtered news."""
    logger.info("Summarising filtered news…")
    return _chat(_SUMMARISE_SYSTEM, f"News:\n{filtered_news}", temperature=0.4)


# ── Prompt 3: Caption Generator ──────────────────────────────────────────────

_CAPTION_SYSTEM = """
You are a social media expert.

Convert the following summary into an Instagram caption.

Requirements:
- Start with a strong hook (first line attention-grabbing)
- Keep total length under 150 words
- Tone: informative + engaging
- Make it easy to read
- Add spacing between paragraphs for readability
- End with a question or call-to-action to boost engagement
"""


def generate_caption(summary: str) -> str:
    """Returns a ready-to-post Instagram caption."""
    logger.info("Generating Instagram caption…")
    return _chat(_CAPTION_SYSTEM, f"Summary:\n{summary}", temperature=0.8)


# ── Prompt 4: Hashtag Generator ──────────────────────────────────────────────

_HASHTAG_SYSTEM = """
Generate 10–15 relevant hashtags for an Instagram post about this topic.

Rules:
- Mix trending + niche hashtags
- Focus areas: AI, global news, technology
- Avoid spammy or banned tags
- Return them on a single line separated by spaces, each starting with #
"""


def generate_hashtags(summary: str) -> str:
    """Returns a space-separated string of hashtags."""
    logger.info("Generating hashtags…")
    return _chat(_HASHTAG_SYSTEM, f"Content:\n{summary}", temperature=0.5)


# ── Prompt 5: Image Prompt Generator ─────────────────────────────────────────

_IMAGE_PROMPT_SYSTEM = """
You are an AI visual prompt engineer.

Create a single prompt for an AI image generator (DALL-E 3).

Requirements:
- Style: modern, news-style, cinematic, photorealistic
- NO text, letters, or words inside the image
- High contrast and dramatic lighting
- Subject should visually represent the news topic
- Max 200 characters
"""


def generate_image_prompt(summary: str) -> str:
    """Returns a concise DALL-E image generation prompt."""
    logger.info("Generating image prompt…")
    return _chat(_IMAGE_PROMPT_SYSTEM, f"Content:\n{summary}", temperature=0.7)


# ── Full pipeline ─────────────────────────────────────────────────────────────

def run_content_pipeline(articles: list[dict[str, str]]) -> dict[str, Any]:
    """
    Runs all five content steps in sequence.

    Returns a dict with keys:
        filtered_news, summary, caption, hashtags, image_prompt
    """
    filtered = filter_news(articles)
    if not filtered:
        raise ValueError("No usable articles after filtering.")

    summary = summarise_news(filtered)
    caption = generate_caption(summary)
    hashtags = generate_hashtags(summary)
    image_prompt = generate_image_prompt(summary)

    return {
        "filtered_news": filtered,
        "summary": summary,
        "caption": caption,
        "hashtags": hashtags,
        "image_prompt": image_prompt,
    }
