# Lakwa — Swiggy-powered Telegram Mini App

Lakwa keeps its own Mini App interface while integrating with Swiggy's food platform.

## Run locally

```bash
python -m pip install -r requirements.txt
export BOT_TOKEN="YOUR_TELEGRAM_BOT_TOKEN"
export WEBAPP_URL="https://YOUR_PUBLIC_HTTPS_DOMAIN/"
python main.py
```

Open your Telegram bot and send `/start`. Tap **Open Lakwa Food**.

## Render deployment

Create a **Web Service** from this repository and select branch `telegram-mini-app`.

- Build command: `pip install -r requirements.txt`
- Start command: `python main.py`

Environment variables:

| Variable | Value |
|---|---|
| `BOT_TOKEN` | Private token from BotFather |
| `WEBAPP_URL` | Public HTTPS URL of this Render service, ending in `/` |
| `DEFAULT_LAT` | Optional default latitude |
| `DEFAULT_LNG` | Optional default longitude |
| `SWIGGY_MCP_URL` | Optional; defaults to `https://mcp.swiggy.com/food` |

## Current Mini App features

- Restaurant listing and search using the existing Swiggy API client
- Cuisine shortcuts and menu browsing
- Existing Lakwa UI, styling and local cart preview
- Device location selection (with browser permission)

## Swiggy official integration status

The separate `integrations/swiggy_mcp.py` module adds a stateless JSON-RPC transport for the official Swiggy Builders Club Food MCP server. It supports JSON and server-sent-event responses and requires a user-authorized Bearer access token for each call.

The original `swiggy_api.py` and `swiggy_endpoints.json` files are intentionally unchanged.

The following are **not yet enabled**:
- Per-customer Swiggy OAuth 2.1 + PKCE authorization and callback
- Secure per-user access/refresh-token storage and refresh rotation
- Mapping Lakwa UI actions to Swiggy's official restaurant, menu, cart, payment and order tools
- Live checkout, payment, order placement and tracking

`GET /api/integrations/swiggy/status` reports the current state. It intentionally reports checkout as disabled until the per-user authorization and secure session layer is implemented and tested. Do not store a shared customer token in a global Render environment variable.

Swiggy's current developer quickstart documents MCP over `https://mcp.swiggy.com/food`, OAuth 2.1 with PKCE, and production access/redirect allowlisting. Start with the official docs at https://mcp.swiggy.com/builders/docs/start/developer/ and apply for production access at https://mcp.swiggy.com/builders/access/.

## Security

Never commit bot tokens, Swiggy access/refresh tokens, session cookies, OTPs, or personal data. Never ask customers to share Swiggy passwords or OTPs with Lakwa.
