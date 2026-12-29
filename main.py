"""Lakwa Telegram Mini App: FastAPI API bridge + aiogram launcher."""
import asyncio
import os
from pathlib import Path
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from swiggy_api import SwiggyAPI, SwiggyAPIError
from integrations.swiggy_mcp import SwiggyMCPClient

BASE_DIR = Path(__file__).resolve().parent
WEBAPP_URL = os.getenv("WEBAPP_URL", "").rstrip("/")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DEFAULT_LAT = float(os.getenv("DEFAULT_LAT", "28.9845"))
DEFAULT_LNG = float(os.getenv("DEFAULT_LNG", "77.7064"))
SWIGGY_MCP_URL = os.getenv("SWIGGY_MCP_URL", "https://mcp.swiggy.com/food")
bot = Bot(BOT_TOKEN) if BOT_TOKEN else None
dp = Dispatcher()
polling_task = None
swiggy_mcp = SwiggyMCPClient(endpoint=SWIGGY_MCP_URL)

def api_for(lat, lng):
    return SwiggyAPI(lat=lat, lng=lng)

@dp.message(CommandStart())
async def start(message: Message):
    if not WEBAPP_URL:
        await message.answer("Mini App URL configured nahi hai. Admin se WEBAPP_URL set karwao.")
        return
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🍔 Open Lakwa Food", web_app=WebAppInfo(url=WEBAPP_URL))
    ]])
    await message.answer("🍽️ <b>Welcome to Lakwa Food</b>\nRestaurants explore karo, menu dekho aur apna food cart banao.", reply_markup=keyboard, parse_mode="HTML")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global polling_task
    if bot:
        polling_task = asyncio.create_task(dp.start_polling(bot))
    yield
    if polling_task:
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            pass
    if bot:
        await bot.session.close()

app = FastAPI(title="Lakwa Telegram Mini App", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "webapp"), name="static")

@app.get("/", response_class=HTMLResponse)
async def home():
    return (BASE_DIR / "webapp" / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "bot_configured": bool(BOT_TOKEN),
        "mini_app_url_configured": bool(WEBAPP_URL),
        "swiggy_official_mcp_transport": "ready",
        "swiggy_user_authorization": "not_connected",
    }

@app.get("/api/integrations/swiggy/status")
async def swiggy_integration_status():
    return {
        "provider": "Swiggy Builders Club",
        "transport": "MCP",
        "transport_ready": True,
        "user_authorization": "not_connected",
        "checkout_enabled": False,
        "message": (
            "Official Swiggy MCP transport is installed. Each customer still needs "
            "their own Swiggy OAuth authorization and secure per-user token storage "
            "before live cart, checkout, payment, or order placement can be enabled."
        ),
    }

@app.get("/api/landing")
async def landing(lat: float = DEFAULT_LAT, lng: float = DEFAULT_LNG):
    try:
        return await run_in_threadpool(api_for(lat, lng).landing)
    except (SwiggyAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@app.get("/api/restaurants")
async def restaurants(lat: float = DEFAULT_LAT, lng: float = DEFAULT_LNG, offset: str | None = None):
    try:
        return await run_in_threadpool(lambda: api_for(lat, lng).restaurants(offset=offset))
    except (SwiggyAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@app.get("/api/search")
async def search(q: str = Query(min_length=1, max_length=100), lat: float = DEFAULT_LAT, lng: float = DEFAULT_LNG):
    try:
        return await run_in_threadpool(lambda: api_for(lat, lng).search(q))
    except (SwiggyAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@app.get("/api/suggestions")
async def suggestions(q: str = Query(min_length=1, max_length=100), lat: float = DEFAULT_LAT, lng: float = DEFAULT_LNG):
    try:
        return await run_in_threadpool(lambda: api_for(lat, lng).suggestions(q))
    except (SwiggyAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@app.get("/api/menu/{restaurant_id}")
async def menu(restaurant_id: str, lat: float = DEFAULT_LAT, lng: float = DEFAULT_LNG):
    try:
        return await run_in_threadpool(lambda: api_for(lat, lng).menu(restaurant_id))
    except (SwiggyAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
