"""WhatsApp auto-reply bot — webhook server for the WhatsApp Cloud API."""
import hashlib
import hmac
import logging
import time

from fastapi import FastAPI, Query, Request, Response

from . import ai, whatsapp
from .config import settings
from .rules import RuleEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("bot")

app = FastAPI(title="WhatsApp Auto-Reply Bot")
engine = RuleEngine(settings.rules_file)

# WhatsApp redelivers webhooks on slow/failed responses; remember recent
# message ids so the user never gets the same auto-reply twice.
_seen: dict[str, float] = {}
_SEEN_TTL = 600


def _already_seen(message_id: str) -> bool:
    now = time.monotonic()
    for mid, ts in list(_seen.items()):
        if now - ts > _SEEN_TTL:
            del _seen[mid]
    if message_id in _seen:
        return True
    _seen[message_id] = now
    return False


def _valid_signature(raw_body: bytes, header: str | None) -> bool:
    if not settings.app_secret:
        return True  # verification disabled (dev mode)
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(settings.app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


@app.get("/")
async def health() -> dict:
    return {"status": "ok", "dry_run": settings.dry_run, "ai_fallback": ai.enabled()}


@app.get("/webhook")
async def verify_webhook(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
) -> Response:
    """Meta calls this once when you register the webhook URL."""
    if mode == "subscribe" and token == settings.verify_token:
        return Response(content=challenge, media_type="text/plain")
    return Response(status_code=403)


@app.post("/webhook")
async def receive_webhook(request: Request) -> dict:
    raw = await request.body()
    if not _valid_signature(raw, request.headers.get("X-Hub-Signature-256")):
        log.warning("Rejected webhook with bad signature")
        return {"status": "invalid signature"}

    data = await request.json()
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message in value.get("messages", []):
                await _handle_message(message)
    # Always 200 quickly, or Meta retries and eventually disables the webhook.
    return {"status": "ok"}


async def _handle_message(message: dict) -> None:
    message_id = message.get("id", "")
    sender = message.get("from", "")
    if not sender or _already_seen(message_id):
        return

    if message.get("type") != "text":
        await whatsapp.send_text(
            sender,
            "Sorry, I can only read text messages for now. "
            "Please type your question and I'll help! 🙂",
        )
        return

    text = message["text"]["body"]
    log.info("Message from %s: %r", sender, text)
    await whatsapp.mark_read(message_id)

    reply = engine.match(text)
    source = "rule"
    if reply is None and ai.enabled():
        reply = await ai_fallback(text)
        source = "ai"
    if reply is None:
        reply = engine.fallback
        source = "fallback"

    log.info("Replying to %s via %s", sender, source)
    await whatsapp.send_text(sender, reply)


async def ai_fallback(text: str) -> str | None:
    return await ai.ai_reply(text, engine.ai_system_prompt)
