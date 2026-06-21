"""Financial Modeling Prep — US stocks, crypto, USD/INR. Key from .env."""
import httpx
from ..config import FMP_API_KEY

BASE = "https://financialmodelingprep.com/stable"


def _get(path, **params):
    if not FMP_API_KEY:
        return None
    params["apikey"] = FMP_API_KEY
    r = httpx.get(f"{BASE}/{path}", params=params, timeout=30)
    if r.status_code != 200:
        return None
    return r.json()


def us_history(symbol: str, frm: str, to: str):
    """Daily closes for a US stock. Returns [(date, close), ...] ascending."""
    j = _get("historical-price-eod/light", symbol=symbol, **{"from": frm, "to": to})
    if not isinstance(j, list):
        return []
    return sorted((r["date"], float(r["price"])) for r in j)


def crypto_history(symbol: str, frm: str, to: str):
    j = _get("historical-price-eod/light", symbol=symbol, **{"from": frm, "to": to})
    if not isinstance(j, list):
        return []
    return sorted((r["date"], float(r["price"])) for r in j)


def usd_inr():
    j = _get("quote-short", symbol="USDINR")
    if isinstance(j, list) and j:
        return float(j[0].get("price"))
    return None
