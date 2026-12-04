"""Strike server: one process, every device opens it in a browser.

Run:  uvicorn strike.app:app --host 0.0.0.0 --port 8700
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from . import __version__
from .clock import et, in_session
from .config import GuardConfig
from .feed import MockFeed
from .guards import DayState, should_flatten

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Strike", version=__version__)
cfg = GuardConfig.load()
day = DayState()      # one shared day state: every device sees the same limits
feed = MockFeed()     # Phase 1: swap for MassiveFeed when the key is in


def guard_status(now: datetime) -> dict:
    cooldown_left = 0
    if day.last_loss_at:
        left = cfg.cooldown_minutes * 60 - (now - day.last_loss_at).total_seconds()
        cooldown_left = max(0, int(left))
    return {
        "pnl": round(day.total_pnl, 2),
        "loss_limit": -cfg.daily_loss_limit,
        "profit_target": cfg.daily_profit_target,
        "trades": day.trades_today,
        "max_trades": cfg.max_trades_per_day,
        "locked": day.locked or day.total_pnl >= cfg.daily_profit_target,
        "loss_hit": day.total_pnl <= -cfg.daily_loss_limit,
        "cooldown_left_s": cooldown_left,
        "in_session": in_session(now),
        "flatten_now": should_flatten(now, cfg),
        "clock_et": et(now).strftime("%H:%M:%S"),
        "no_entries_after": cfg.no_entries_after.strftime("%H:%M"),
        "flatten_at": cfg.flatten_at.strftime("%H:%M"),
        "max_dollars": cfg.max_dollars_per_order,
        "min_price": cfg.min_price,
    }


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/healthz")
def healthz():
    return {"ok": True, "version": __version__, "feed": feed.source}


@app.get("/api/guards")
def api_guards():
    return guard_status(datetime.now(timezone.utc))


@app.get("/api/positions")
def api_positions():
    return [
        {"symbol": s, "qty": p.qty, "avg": p.avg_price, "last": p.last_price, "unrealized": round(p.unrealized, 2)}
        for s, p in day.positions.items()
    ]


@app.get("/api/snapshot/{symbol}")
def api_snapshot(symbol: str):
    return feed.snapshot(symbol).to_dict()


@app.websocket("/ws/{symbol}")
async def ws(websocket: WebSocket, symbol: str):
    await websocket.accept()
    try:
        while True:
            now = datetime.now(timezone.utc)
            await websocket.send_json({"snap": feed.snapshot(symbol).to_dict(), "guards": guard_status(now)})
            await asyncio.sleep(0.25)
    except (WebSocketDisconnect, RuntimeError):
        pass
