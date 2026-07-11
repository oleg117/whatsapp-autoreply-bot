"""Outbound WhatsApp Cloud API calls."""
import logging

import httpx

from .config import settings

log = logging.getLogger("bot.whatsapp")


async def send_text(to: str, body: str) -> dict:
    """Send a plain text message. In DRY_RUN mode, log instead of sending."""
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body},
    }
    if settings.dry_run:
        log.info("[DRY_RUN] would send to %s: %r", to, body)
        return {"dry_run": True, "to": to, "body": body}

    headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(settings.graph_url, json=payload, headers=headers)
    if resp.status_code >= 400:
        log.error("WhatsApp API error %s: %s", resp.status_code, resp.text)
    resp.raise_for_status()
    return resp.json()


async def mark_read(message_id: str) -> None:
    """Mark an incoming message as read (blue ticks). Best effort."""
    if settings.dry_run:
        log.info("[DRY_RUN] would mark read: %s", message_id)
        return
    payload = {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": message_id,
    }
    headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            await client.post(settings.graph_url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        log.warning("mark_read failed: %s", exc)
