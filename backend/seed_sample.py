"""Generate self-contained SAMPLE data so the dashboard works offline.

The live sources (FMP / Alpha Vantage / Zerodha) need API keys, and they are
the only things that fill the `prices` and `nav_history` tables — so without
keys the NAV charts come up empty. For a fresh Codespace or demo, this script
loads the committed sample holdings + trades and then *synthesizes* plausible
daily price history and weekly NAV snapshots, so every chart renders with no
keys: holdings table, allocation, per-holding price line, reconstructed NAV
(blue) and forward NAV (green).

Idempotent and safe: it reloads holdings/trades each run, but only synthesizes
prices/NAV when the `prices` table is empty, so it never clobbers real data
pulled in from a configured source.

Run from the repo root:  python -m backend.seed_sample
"""
import random
from datetime import date, timedelta

from . import ingest
from .db import conn, init_db, save_prices


def _business_days(start: date, end: date):
    d, one = start, timedelta(days=1)
    while d <= end:
        if d.weekday() < 5:  # Mon–Fri
            yield d
        d += one


def _synth_series(symbol, start, start_price, end, end_price):
    """Deterministic daily price path trending start_price -> end_price."""
    rng = random.Random(f"pfm:{symbol}")
    days = list(_business_days(start, end))
    n = max(len(days) - 1, 1)
    z = 0.0  # mean-reverting noise term
    out = []
    for i, d in enumerate(days):
        trend = start_price + (end_price - start_price) * (i / n)
        z = z * 0.9 + rng.gauss(0, 0.013)  # gentle daily wiggle, bounded
        out.append((d.isoformat(), round(max(trend * (1 + z), 0.01), 2)))
    if out:  # pin the last point to the real LTP so charts line up
        out[-1] = (out[-1][0], round(end_price, 2))
    return out


def _units_at(trades, t_iso):
    return sum((q if s == "buy" else -q) for d, s, q, _ in trades if d <= t_iso)


def _invested_at(trades, t_iso):
    return sum(q * p for d, s, q, p in trades if d <= t_iso and s == "buy")


def main():
    init_db()
    ingest.load_portfolio()  # holdings + trades from seed_*.sample.json

    with conn() as c:
        n_px = c.execute("SELECT COUNT(*) n FROM prices").fetchone()["n"]
        if n_px:
            print(f"[sample] prices already present ({n_px} rows) — leaving as-is")
            return
        holds = c.execute("SELECT symbol, ltp, avg_cost FROM holdings").fetchall()
        trade_rows = c.execute(
            "SELECT symbol, trade_date, side, qty, price FROM trades"
        ).fetchall()

    trades_by = {}
    for t in trade_rows:
        trades_by.setdefault(t["symbol"], []).append(
            (t["trade_date"], t["side"], t["qty"], t["price"])
        )
    for v in trades_by.values():
        v.sort()

    today = date.today()
    price_map = {}
    with conn() as c:
        for h in holds:
            sym = h["symbol"]
            ts = trades_by.get(sym)
            if ts:
                start = date.fromisoformat(ts[0][0])
                start_price = ts[0][3]
            else:
                start, start_price = today - timedelta(days=365), (h["avg_cost"] or h["ltp"] or 100.0)
            series = _synth_series(sym, start, start_price, today, h["ltp"] or start_price)
            save_prices(c, sym, series)
            price_map[sym] = series
            print(f"[sample] {sym}: {len(series)} synthetic price points")

    # weekly forward NAV snapshots for the trailing ~6 months
    def price_at(sym, t_iso):
        p = None
        for d_iso, close in price_map.get(sym, []):
            if d_iso <= t_iso:
                p = close
            else:
                break
        return p

    snaps, d = [], today - timedelta(weeks=26)
    while d <= today:
        t_iso, total, invested = d.isoformat(), 0.0, 0.0
        for h in holds:
            ts = trades_by.get(h["symbol"], [])
            u, pr = _units_at(ts, t_iso), price_at(h["symbol"], t_iso)
            if u > 1e-9 and pr is not None:
                total += u * pr
            invested += _invested_at(ts, t_iso)
        if total > 0:
            snaps.append((t_iso, round(total), round(invested), 100))
        d += timedelta(weeks=1)

    with conn() as c:
        c.executemany(
            "INSERT OR REPLACE INTO nav_history(snap_date,total_value,invested,covered_pct) VALUES(?,?,?,?)",
            snaps,
        )
    print(f"[sample] {len(snaps)} weekly NAV snapshots")


if __name__ == "__main__":
    main()
