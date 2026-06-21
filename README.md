# Portfolio App (local, server-based)

Your dashboard, converted from a single static file into a small **FastAPI**
server + browser frontend. The server can do what the static report could not:
call AMFI/Zerodha/Alpha Vantage/FMP, store your keys safely, and build a real
historical NAV by recording value every day.

## What's inside
```
portfolio-app/
  backend/
    main.py            FastAPI app + API routes + daily scheduler
    config.py          loads keys from .env
    db.py              SQLite schema + helpers
    ingest.py          pull holdings/trades/prices into the DB
    nav.py             historical NAV reconstruction + daily snapshot
    sources/           amfi.py  fmp.py  alphavantage.py  zerodha.py
  frontend/index.html  API-driven dashboard (Chart.js)
  data/                SQLite db + your seed_holdings.json / seed_trades.json
  requirements.txt  .env.example
```
It ships **pre-seeded with your real portfolio** (38 holdings, 570 trades), so it
works on first run even before you add any keys.

## Run it (macOS)
```bash
cd portfolio-app
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then edit .env to add keys (optional to start)
uvicorn backend.main:app --reload --port 8000
```
Open http://localhost:8000

The dot row at the top shows which data sources are active (green = key present).

## Run in the cloud (GitHub Codespaces) — edit & browse from your phone
The repo ships a `.devcontainer/`, so you can develop and view the app from any
device (including mobile) without touching your local network:

1. On GitHub: **Code ▸ Codespaces ▸ Create codespace** (on your branch).
2. It installs `requirements.txt` and auto-starts the app with `--reload`.
3. Open the **Ports** panel and tap the forwarded **8000** URL to view it.

Because the codespace runs in the cloud, the preview URL works over any mobile
network — no IPv6, router, or firewall setup needed. Edits in the browser editor
hot-reload the running app. Note: a fresh codespace has no `.env` keys and uses
sample data until you add keys and refresh.

## Turning on each data source (edit `.env`)
- **AMFI (mutual fund NAVs)** — works with no key. Powers MF history out of the box.
- **FMP** — paste `FMP_API_KEY`. Adds US stock + Bitcoin history and USD/INR.
- **Alpha Vantage** — paste `ALPHAVANTAGE_API_KEY`. Adds Indian (BSE) stock history (free tier ~25 calls/day).
- **Zerodha Kite** — `KITE_API_KEY`, `KITE_API_SECRET`, daily `KITE_ACCESS_TOKEN` (below). The authoritative source for your NSE holdings + history. No static IP needed for reads.

After adding keys, click **↻ Refresh data** (or wait for the 8pm daily job) to pull prices.

## Generating the Kite access token (once per day)
Kite tokens expire daily. Quick flow:
```python
from kiteconnect import KiteConnect
kite = KiteConnect(api_key="YOUR_KITE_API_KEY")
print(kite.login_url())          # open in browser, log in, copy request_token from redirect URL
data = kite.generate_session("REQUEST_TOKEN", api_secret="YOUR_KITE_API_SECRET")
print(data["access_token"])      # paste into .env as KITE_ACCESS_TOKEN, then restart
```
(You can automate this later; for personal use, a daily paste is fine.)

## How the historical NAV works
`nav.py` walks weekly from your first trade to today and computes
`units_held(date) × price(date)` for every holding that has prices in the DB,
summing to a portfolio value line. A daily job also records the live total.
As you enable more sources (especially Zerodha for NSE), the reconstructed line's
coverage rises toward 100% automatically.

## Setup on a fresh clone (another machine)
```bash
git clone git@github.com:atanudey/pfm.git
cd pfm            # or pfm/portfolio-app if you nested it
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your keys
uvicorn backend.main:app --host :: --port 8000   # use the venv's uvicorn
```
**Your real holdings/trades are NOT in the repo** — `data/seed_holdings.json` and
`data/seed_trades.json` are git-ignored. On a fresh clone the app starts with the
committed **`*.sample.json`** demo data so it runs immediately. To use your real
data on that machine, copy your private seed files into `data/` (same filenames),
or configure Zerodha and hit **Refresh** to pull live holdings.

> Tip: if `uvicorn: command not found`, you're outside the venv — run
> `./.venv/bin/uvicorn backend.main:app --host :: --port 8000`.

## Notes
- `.env` and `data/portfolio.db` should NOT be committed (see `.gitignore`).
- SQLite is fine for personal use; switch `db.py` to Postgres if you ever host it.
- To deploy later (Render/Railway/VPS), the only change is hosting + secrets;
  a VPS also gives a static outbound IP if you add Zerodha *order* placement.
