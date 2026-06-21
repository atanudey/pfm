"""Zerodha Kite Connect — authoritative holdings, tradebook, NSE historical.

Auth: api_key + api_secret + a daily access_token. The access token is created
once per day via the login flow (see README -> "Generating the Kite token").
No static IP needed for READS (holdings/positions/historical); only order
placement requires a whitelisted static IP.
"""
from ..config import KITE_API_KEY, KITE_ACCESS_TOKEN

try:
    from kiteconnect import KiteConnect
except Exception:  # library optional until you set up Zerodha
    KiteConnect = None


def _client():
    if not (KiteConnect and KITE_API_KEY and KITE_ACCESS_TOKEN):
        return None
    k = KiteConnect(api_key=KITE_API_KEY)
    k.set_access_token(KITE_ACCESS_TOKEN)
    return k


def holdings():
    """Current equity holdings. Returns [] if Kite not configured."""
    k = _client()
    if not k:
        return []
    out = []
    for h in k.holdings():
        out.append(
            {
                "symbol": h["tradingsymbol"],
                "qty": h["quantity"] + h.get("t1_quantity", 0),
                "avg_cost": h["average_price"],
                "ltp": h["last_price"],
                "isin": h.get("isin"),
            }
        )
    return out


def historical(instrument_token: int, frm: str, to: str, interval: str = "day"):
    """Daily candles for an instrument. Returns [(date, close), ...]."""
    k = _client()
    if not k:
        return []
    candles = k.historical_data(instrument_token, frm, to, interval)
    return [(c["date"].strftime("%Y-%m-%d"), float(c["close"])) for c in candles]


def instruments(exchange: str = "NSE"):
    """Master list to map tradingsymbol -> instrument_token (cache this daily)."""
    k = _client()
    if not k:
        return []
    return k.instruments(exchange)
