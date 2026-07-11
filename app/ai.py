"""Optional Claude-powered fallback for questions no rule matches."""
import logging

import anthropic

from .config import settings

log = logging.getLogger("bot.ai")

_client: anthropic.AsyncAnthropic | None = None


def enabled() -> bool:
    return bool(settings.anthropic_api_key)


def _get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    return _client


async def ai_reply(user_text: str, system_prompt: str) -> str | None:
    """Ask Claude for a short reply. Returns None on refusal or API failure."""
    try:
        response = await _get_client().messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": user_text}],
        )
    except anthropic.APIError as exc:
        log.error("Claude API error: %s", exc)
        return None

    if response.stop_reason == "refusal":
        log.warning("Claude refused to answer (request id %s)", response._request_id)
        return None

    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return text or None
