import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ["DRY_RUN"] = "true"
os.environ["WHATSAPP_VERIFY_TOKEN"] = "change-me"
os.environ["RULES_FILE"] = str(pathlib.Path(__file__).resolve().parent.parent / "config" / "replies.yaml")
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("WHATSAPP_APP_SECRET", None)

from fastapi.testclient import TestClient

from app.main import app, engine

client = TestClient(app)


def _webhook_payload(text: str, msg_id: str = "wamid.test1") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [{
            "id": "0",
            "changes": [{
                "field": "messages",
                "value": {
                    "messaging_product": "whatsapp",
                    "metadata": {"phone_number_id": "123"},
                    "messages": [{
                        "from": "15551234567",
                        "id": msg_id,
                        "timestamp": "0",
                        "type": "text",
                        "text": {"body": text},
                    }],
                },
            }],
        }],
    }


def test_rule_matching():
    assert "pricing" in engine.match("How much does it cost?").lower()
    assert "open" in engine.match("what are your opening hours").lower()
    assert "delivery" in engine.match("do you do DELIVERY to my area?").lower()
    assert engine.match("qwertyasdf") is None


def test_regex_rule():
    assert "order" in engine.match("where is my order #4512").lower()


def test_webhook_verification():
    resp = client.get("/webhook", params={
        "hub.mode": "subscribe",
        "hub.verify_token": "change-me",
        "hub.challenge": "42",
    })
    assert resp.status_code == 200
    assert resp.text == "42"

    resp = client.get("/webhook", params={
        "hub.mode": "subscribe",
        "hub.verify_token": "wrong",
        "hub.challenge": "42",
    })
    assert resp.status_code == 403


def test_incoming_message_dry_run(caplog):
    with caplog.at_level("INFO"):
        resp = client.post("/webhook", json=_webhook_payload("hello there", "wamid.a"))
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert any("[DRY_RUN] would send" in r.message for r in caplog.records)


def test_duplicate_message_ignored(caplog):
    payload = _webhook_payload("hi", "wamid.dup")
    client.post("/webhook", json=payload)
    caplog.clear()
    with caplog.at_level("INFO"):
        client.post("/webhook", json=payload)
    assert not any("[DRY_RUN] would send" in r.message for r in caplog.records)


def test_unknown_text_gets_fallback(caplog):
    with caplog.at_level("INFO"):
        client.post("/webhook", json=_webhook_payload("xyzzy plugh", "wamid.f"))
    sends = [r.message for r in caplog.records if "[DRY_RUN] would send" in r.message]
    assert sends and "didn't quite catch" in sends[0]
