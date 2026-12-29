# Lakwa — Swiggy API + Telegram Mini App

Lakwa contains the existing Swiggy API client and a standalone Telegram Mini App.

## Run locally

```bash
python -m pip install -r requirements.txt
export BOT_TOKEN="YOUR_TELEGRAM_BOT_TOKEN"
export WEBAPP_URL="https://YOUR_PUBLIC_HTTPS_DOMAIN/"
python main.py
```

Open your Telegram bot and send `/start`. Tap **Open Swiggy Food**.

## Render deployment

Create a **Web Service** from this repository and select branch `telegram-mini-app`.

- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `python main.py`

Set these environment variables:

| Variable | Value |
|---|---|
| `BOT_TOKEN` | Token from BotFather |
| `WEBAPP_URL` | Public HTTPS URL of this Render service, ending in `/` |
| `DEFAULT_LAT` | Optional default latitude (defaults to Meerut example coordinates) |
| `DEFAULT_LNG` | Optional default longitude (defaults to Meerut example coordinates) |

After the first deployment, copy the Render HTTPS URL into `WEBAPP_URL` and redeploy. The Telegram Mini App requires HTTPS. Keep a single running instance because the bot uses Telegram long polling.

## Included Mini App features

- Restaurant listing and search
- Cuisine shortcuts
- Restaurant menu browsing
- Local cart preview and item quantity controls
- Device location selection (with browser permission)

## API limitations

The Mini App uses the existing `swiggy_api.py` public GET methods. Cart and coupon endpoints require a valid logged-in Swiggy session and are not connected to this UI. The current API client does not implement OTP login, checkout, payment, or order placement. The cart shown in the Mini App is a local preview only; it does not submit an order.

Swiggy endpoints are unofficial and may change or block requests. Do not commit bot tokens, session cookies, usertokens, or other credentials.
