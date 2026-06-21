"""AMFI mutual-fund NAVs via the free mfapi.in mirror (no key needed).

A server CAN call this directly (unlike the Cowork sandbox) — this is the
big win of going server-based for Indian mutual funds.
"""
import httpx

BASE = "https://api.mfapi.in"


def search(query: str):
    """Return [{schemeCode, schemeName}] matches."""
    r = httpx.get(f"{BASE}/mf/search", params={"q": query}, timeout=20)
    r.raise_for_status()
    return r.json()


def nav_history(scheme_code: int):
    """Full daily NAV history: returns [(date 'YYYY-MM-DD', nav float), ...] ascending."""
    r = httpx.get(f"{BASE}/mf/{scheme_code}", timeout=30)
    r.raise_for_status()
    data = r.json().get("data", [])
    out = []
    for row in data:
        d = row["date"]  # 'DD-MM-YYYY'
        dd, mm, yy = d.split("-")
        out.append((f"{yy}-{mm}-{dd}", float(row["nav"])))
    out.sort()
    return out


def latest_nav(scheme_code: int):
    h = nav_history(scheme_code)
    return h[-1] if h else None
