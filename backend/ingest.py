"""Pull data from sources into the DB.

Day-1 it runs on the seed files (your real exported portfolio) so the app works
immediately. As you add keys/token in .env, the matching source turns on:
  - Zerodha  -> live holdings + NSE historical
  - FMP      -> US stock + crypto history, USD/INR
  - AlphaV   -> Indian (BSE) stock history
  - AMFI     -> mutual-fund NAV history (no key)
"""
import json
from datetime import date, timedelta
from .config import DATA_DIR, USD_INR_FALLBACK
from .db import conn, init_db, upsert_holding, save_prices
from .sources import amfi, fmp, alphavantage, zerodha


def _seed(name):
    """Load real seed file if present; else fall back to the committed .sample."""
    p = DATA_DIR / name
    if not p.exists():
        p = DATA_DIR / name.replace(".json", ".sample.json")
    return json.loads(p.read_text()) if p.exists() else []


def load_portfolio():
    """Load holdings + trades. Prefers Zerodha live; falls back to seed files."""
    init_db()
    z = zerodha.holdings()  # [] if not configured
    seed_h = _seed("seed_holdings.json")
    seed_t = _seed("seed_trades.json")
    with conn() as c:
        # holdings: merge live Zerodha LTP/qty over seed metadata where possible
        live_by_sym = {h["symbol"]: h for h in z}
        for h in seed_h:
            sym = h["symbol"]
            lv = live_by_sym.get(sym.replace("-E", ""))
            if lv:
                h = {**h, "qty": lv["qty"], "ltp": lv["ltp"],
                     "current_value": round(lv["qty"] * lv["ltp"]),
                     "isin": lv.get("isin") or h.get("isin")}
            upsert_holding(c, _norm(h))
        # trades
        c.execute("DELETE FROM trades")
        for t in seed_t:
            c.execute("INSERT INTO trades(symbol,trade_date,side,qty,price) VALUES(?,?,?,?,?)",
                      (t["symbol"], t["date"], t["side"], t["qty"], t["price"]))


def _norm(h):
    return {
        "symbol": h.get("symbol"), "name": h.get("name", h.get("symbol")),
        "account": h.get("account", ""), "sector": h.get("sector", ""),
        "geo": h.get("geo", ""), "instr": h.get("instr", ""),
        "qty": h.get("qty"), "avg_cost": h.get("avgCost") or h.get("avg_cost"),
        "ltp": h.get("ltp"), "invested": h.get("invested"),
        "current_value": h.get("currentValue") or h.get("current_value"),
        "isin": h.get("isin"),
    }


def refresh_prices():
    """Fetch daily price history for each holding from the best available source."""
    init_db()
    fx = fmp.usd_inr() or USD_INR_FALLBACK
    frm = (date.today() - timedelta(days=365 * 3)).isoformat()
    to = date.today().isoformat()
    with conn() as c:
        rows = c.execute("SELECT * FROM holdings").fetchall()
        for h in rows:
            sym, acct, instr = h["symbol"], h["account"], h["instr"]
            series = []
            try:
                if acct == "Vested":                                   # US stock (USD->INR)
                    series = [(d, p * fx) for d, p in fmp.us_history(sym, frm, to)]
                elif sym == "BTC":                                     # crypto (USD->INR)
                    series = [(d, p * fx) for d, p in fmp.crypto_history("BTCUSD", frm, to)]
                elif instr == "Mutual Fund":                          # AMFI NAV (no key)
                    code = _mf_code(c, h)
                    if code:
                        series = amfi.nav_history(code)
                elif acct == "Zerodha":                               # NSE: Zerodha first, else AlphaV BSE
                    series = _zerodha_hist(c, sym, frm, to) or alphavantage.bse_history(sym.replace("-E", ""))
            except Exception as e:
                print(f"  price fetch failed for {sym}: {e}")
            if series:
                save_prices(c, sym, series)
                print(f"  {sym}: {len(series)} price points")


def _mf_code(c, h):
    """Resolve & cache an AMFI scheme code for a mutual-fund holding by name."""
    name = h["name"] or h["symbol"]
    res = amfi.search(name[:24])
    for r in res:  # prefer Direct-Growth
        if "direct" in r["schemeName"].lower() and "growth" in r["schemeName"].lower():
            return r["schemeCode"]
    return res[0]["schemeCode"] if res else None


def _zerodha_hist(c, sym, frm, to):
    return []  # wire instrument_token lookup once Kite is configured (see README)
