"""SQLite schema + tiny helpers. Start simple; swap to Postgres later if needed."""
import sqlite3
from contextlib import contextmanager
from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS holdings (
  symbol TEXT PRIMARY KEY,
  name TEXT, account TEXT, sector TEXT, geo TEXT, instr TEXT,
  qty REAL, avg_cost REAL, ltp REAL,
  invested REAL, current_value REAL, isin TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS trades (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  symbol TEXT, trade_date TEXT, side TEXT, qty REAL, price REAL
);
CREATE TABLE IF NOT EXISTS prices (
  symbol TEXT, price_date TEXT, close REAL,
  PRIMARY KEY (symbol, price_date)
);
CREATE TABLE IF NOT EXISTS nav_history (
  snap_date TEXT PRIMARY KEY,
  total_value REAL, invested REAL, covered_pct REAL
);
"""


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init_db():
    with conn() as c:
        c.executescript(SCHEMA)


def upsert_holding(c, h):
    c.execute(
        """INSERT INTO holdings(symbol,name,account,sector,geo,instr,qty,avg_cost,ltp,invested,current_value,isin,updated_at)
           VALUES(:symbol,:name,:account,:sector,:geo,:instr,:qty,:avg_cost,:ltp,:invested,:current_value,:isin,datetime('now'))
           ON CONFLICT(symbol) DO UPDATE SET
             name=excluded.name,account=excluded.account,sector=excluded.sector,geo=excluded.geo,instr=excluded.instr,
             qty=excluded.qty,avg_cost=excluded.avg_cost,ltp=excluded.ltp,invested=excluded.invested,
             current_value=excluded.current_value,isin=excluded.isin,updated_at=excluded.updated_at""",
        h,
    )


def save_prices(c, symbol, rows):
    """rows: list of (date 'YYYY-MM-DD', close float)."""
    c.executemany(
        "INSERT OR REPLACE INTO prices(symbol,price_date,close) VALUES(?,?,?)",
        [(symbol, d, p) for d, p in rows],
    )
