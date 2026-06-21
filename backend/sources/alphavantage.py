"""Alpha Vantage — Indian (BSE) daily stock history. Key from .env.

Free tier ~25 calls/day; coverage of Indian symbols is via the .BSE suffix
and can be patchy. Server-side the key is safe in an env var.
"""
import httpx
from ..config import ALPHAVANTAGE_API_KEY

BASE = "https://www.alphavantage.co/query"


def bse_history(symbol: str):
    """Daily closes for an Indian stock on BSE. Returns [(date, close), ...] ascending.
    `symbol` should be the plain ticker, e.g. 'TCS' -> queries 'TCS.BSE'.
    """
    if not ALPHAVANTAGE_API_KEY:
        return []
    r = httpx.get(
        BASE,
        params={
            "function": "TIME_SERIES_DAILY",
            "symbol": f"{symbol}.BSE",
            "outputsize": "full",
            "apikey": ALPHAVANTAGE_API_KEY,
        },
        timeout=40,
    )
    if r.status_code != 200:
        return []
    series = r.json().get("Time Series (Daily)", {})
    return sorted((d, float(v["4. close"])) for d, v in series.items())
