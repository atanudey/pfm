"""Central config — loads keys from .env (never hard-code secrets)."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

FMP_API_KEY = os.getenv("FMP_API_KEY", "")
ALPHAVANTAGE_API_KEY = os.getenv("ALPHAVANTAGE_API_KEY", "")
KITE_API_KEY = os.getenv("KITE_API_KEY", "")
KITE_API_SECRET = os.getenv("KITE_API_SECRET", "")
KITE_ACCESS_TOKEN = os.getenv("KITE_ACCESS_TOKEN", "")

USD_INR_FALLBACK = float(os.getenv("USD_INR_FALLBACK", "94.5"))
APP_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Kolkata")

DB_PATH = ROOT / "data" / "portfolio.db"
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
