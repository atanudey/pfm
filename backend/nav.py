"""Historical NAV reconstruction + daily snapshot.

Value(t) = sum over holdings of units_held(t) * price(t).
units_held comes from the trade history; price from the prices table.
This is the piece the browser sandbox could not do — a server can.
"""
from datetime import date, timedelta
from .db import conn


def _units_at(trades, t_iso):
    u = 0.0
    for tr in trades:
        if tr["trade_date"] <= t_iso:
            u += tr["qty"] if tr["side"] == "buy" else -tr["qty"]
    return u


def reconstruct(weekly=True):
    """Return {'series':[{d,v}], 'coveredPct':x} for holdings that have prices."""
    with conn() as c:
        holds = c.execute("SELECT * FROM holdings").fetchall()
        all_trades = c.execute("SELECT * FROM trades ORDER BY trade_date").fetchall()
        priced = {r["symbol"] for r in c.execute("SELECT DISTINCT symbol FROM prices")}
        # price lookup per symbol: ordered list
        pmap = {}
        for sym in priced:
            pmap[sym] = c.execute(
                "SELECT price_date, close FROM prices WHERE symbol=? ORDER BY price_date", (sym,)
            ).fetchall()

    trades_by = {}
    for t in all_trades:
        trades_by.setdefault(t["symbol"], []).append(t)

    covered = [h for h in holds if h["symbol"] in priced]
    covered_val = sum((h["current_value"] or 0) for h in covered)
    total_val = sum((h["current_value"] or 0) for h in holds) or 1

    def price_at(sym, t_iso):
        p = None
        for row in pmap.get(sym, []):
            if row["price_date"] <= t_iso:
                p = row["close"]
            else:
                break
        return p

    # date grid
    starts = []
    for h in covered:
        ts = trades_by.get(h["symbol"]) or []
        if ts:
            starts.append(ts[0]["trade_date"])
    if not starts:
        return {"series": [], "coveredPct": 0}
    start = date.fromisoformat(min(starts))
    end = date.today()
    step = timedelta(days=7 if weekly else 1)
    series = []
    d = start
    while d <= end:
        t_iso = d.isoformat()
        val = 0.0
        for h in covered:
            u = _units_at(trades_by.get(h["symbol"], []), t_iso)
            if u <= 1e-6:
                continue
            pr = price_at(h["symbol"], t_iso)
            if pr is not None:
                val += u * pr
        if val > 0:
            series.append({"d": t_iso, "v": round(val)})
        d += step
    return {"series": series, "coveredPct": round(covered_val / total_val * 100)}


def snapshot_today():
    """Record today's total value + invested into nav_history (the forward curve)."""
    with conn() as c:
        row = c.execute("SELECT SUM(current_value) cv, SUM(invested) iv FROM holdings").fetchone()
        total = round(row["cv"] or 0)
        inv = round(row["iv"] or 0)
        rec = reconstruct()
        c.execute(
            "INSERT OR REPLACE INTO nav_history(snap_date,total_value,invested,covered_pct) VALUES(?,?,?,?)",
            (date.today().isoformat(), total, inv, rec["coveredPct"]),
        )
    return {"total": total, "invested": inv}
