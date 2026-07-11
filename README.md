# WhatsApp Auto-Reply Bot

A bot that automatically answers WhatsApp messages using the **official WhatsApp Cloud API** (Meta). Incoming questions are matched against configurable keyword/regex rules; anything the rules don't cover can optionally be answered by Claude AI, with a static fallback message as the last resort.

```
customer msg -> Meta webhook -> FastAPI server -> rule engine -> reply
                                                -> (optional) Claude AI
                                                -> fallback message
```

## Demo

| Conversation (bot replies from dry-run logs) | Architecture |
|---|---|
| ![Chat demo](docs/screenshots/01-chat-demo.png) | ![Architecture](docs/screenshots/04-architecture.png) |

| Test suite | Live webhook log |
|---|---|
| ![Tests](docs/screenshots/02-tests.png) | ![Server logs](docs/screenshots/03-server-logs.png) |

## Features

- Official WhatsApp Business Cloud API — no risk of number bans (unlike unofficial libraries)
- Auto-replies configured in one YAML file ([config/replies.yaml](config/replies.yaml)) — no code changes needed to edit answers
- Keyword and regex matching, case-insensitive, any language
- Optional AI fallback (Claude) for free-form questions
- Webhook signature verification (X-Hub-Signature-256)
- Duplicate-delivery protection (Meta redelivers webhooks)
- `DRY_RUN` mode for safe local testing without sending anything
- Marks incoming messages as read (blue ticks)

## Requirements

- Python 3.11+
- A Meta developer account (free)

## Setup

### 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 2. Create the Meta app

1. Go to https://developers.facebook.com → **My Apps** → **Create App** → type **Business**.
2. Add the **WhatsApp** product to the app.
3. Open **WhatsApp → API Setup**. You get:
   - a free **test phone number** and its **Phone number ID** → put into `WHATSAPP_PHONE_NUMBER_ID`
   - a **temporary access token** (24h) → put into `WHATSAPP_TOKEN`
4. Add your own phone as a recipient ("To" field) and send the test template to confirm everything works.

For production, generate a **permanent token**: Business Settings → System Users → create a system user → assign the app with `whatsapp_business_messaging` permission → generate token.

### 3. Run the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Expose it publicly (Meta must reach your webhook over HTTPS). For development:

```bash
ngrok http 8000
```

For production deploy to any host with HTTPS (Railway, Render, a VPS behind Caddy/nginx, etc.).

### 4. Register the webhook

In the Meta app: **WhatsApp → Configuration → Webhook**:

- **Callback URL**: `https://<your-domain>/webhook`
- **Verify token**: the value of `WHATSAPP_VERIFY_TOKEN` from your `.env`
- Click **Verify and save**, then subscribe to the **messages** webhook field.

### 5. Go live

Set `DRY_RUN=false` in `.env`, restart, and message your WhatsApp number — the bot replies automatically.

To message **any** customer number (not just test recipients), the app must be switched to Live mode and the number registered as a real business number in Meta Business Manager. Note: bots can freely reply within 24h of the customer's last message (customer-service window); outside it you need approved template messages.

## Editing the answers

Everything lives in [config/replies.yaml](config/replies.yaml):

```yaml
rules:
  - name: pricing
    keywords: [price, cost, "how much"]   # substring match, case-insensitive
    patterns: ["\\$\\d+"]                  # optional regexes
    reply: |
      Our pricing: ...
```

Rules are checked top-to-bottom; the first match wins. Restart the server after editing.

## Optional: AI fallback

Set `ANTHROPIC_API_KEY` in `.env` (get one at https://console.anthropic.com). When no rule matches, the bot asks Claude to answer briefly in the customer's language, guided by `ai_system_prompt` in the YAML. Without a key, the static `fallback` text is used instead.

## Tests

```bash
pytest
```
