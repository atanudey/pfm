"""FastAPI app: serves the API + the dashboard, runs a daily refresh job."""
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.background import BackgroundScheduler

from .config import (FMP_API_KEY, ALPHAVANTAGE_API_KEY, KITE_ACCESS_TOKEN, APP_TIMEZONE)
from .db import conn, init_db
from . import ingest, nav

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
scheduler = BackgroundScheduler(timezone=APP_TIMEZONE)


def daily_job():
    print("[daily] loading portfolio, refreshing prices, snapshotting NAV…")
    ingest.load_portfolio()
    ingest.refresh_prices()
    nav.snapshot_today()
    print("[daily] done")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # seed/load on startup if empty
    with conn() as c:
        n = c.execute("SELECT COUNT(*) n FROM holdings").fetchone()["n"]
    if n == 0:
        ingest.load_portfolio()
    # daily refresh at 8pm IST (after Indian close & NAV publish)
    scheduler.add_job(daily_job, "cron", hour=20, minute=0, id="daily", replace_existing=True)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="Portfolio App", lifespan=lifespan)


@app.get("/api/holdings")
def api_holdings():
    with conn() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM holdings ORDER BY current_value DESC")]
        summary = c.execute("SELECT SUM(invested) inv, SUM(current_value) cv FROM holdings").fetchone()
    inv, cv = summary["inv"] or 0, summary["cv"] or 0
    return {"holdings": rows, "summary": {"invested": round(inv), "present": round(cv),
            "pnl": round(cv - inv), "returnPct": round((cv - inv) / inv * 100, 2) if inv else 0}}


@app.get("/api/holding/{symbol}")
def api_holding(symbol: str):
    with conn() as c:
        h = c.execute("SELECT * FROM holdings WHERE symbol=?", (symbol,)).fetchone()
        trades = [dict(r) for r in c.execute(
            "SELECT trade_date,side,qty,price FROM trades WHERE symbol=? ORDER BY trade_date DESC", (symbol,))]
        prices = [dict(r) for r in c.execute(
            "SELECT price_date,close FROM prices WHERE symbol=? ORDER BY price_date", (symbol,))]
    return {"holding": dict(h) if h else None, "trades": trades, "prices": prices}


@app.get("/api/compare")
def api_compare():
    with conn() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM holdings")]
    def grp(key):
        g = {}
        for h in rows:
            k = h.get(key) or "?"
            d = g.setdefault(k, {"name": k, "invested": 0, "currentValue": 0})
            d["invested"] += h["invested"] or 0
            d["currentValue"] += h["current_value"] or 0
        for d in g.values():
            d["pnl"] = round(d["currentValue"] - d["invested"])
            d["returnPct"] = round(d["pnl"] / d["invested"] * 100, 1) if d["invested"] else 0
        return list(g.values())
    return {"byGeo": grp("geo"), "byInstr": grp("instr")}


@app.get("/api/nav")
def api_nav():
    rec = nav.reconstruct()
    with conn() as c:
        fwd = [dict(r) for r in c.execute("SELECT snap_date,total_value FROM nav_history ORDER BY snap_date")]
    return {"reconstructed": rec["series"], "coveredPct": rec["coveredPct"], "forward": fwd}


@app.get("/api/sources/status")
def api_sources():
    return {"fmp": bool(FMP_API_KEY), "alphavantage": bool(ALPHAVANTAGE_API_KEY),
            "zerodha": bool(KITE_ACCESS_TOKEN), "amfi": True}


@app.post("/api/refresh")
def api_refresh():
    try:
        daily_job()
        return {"ok": True}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/", StaticFiles(directory=FRONTEND), name="static")
