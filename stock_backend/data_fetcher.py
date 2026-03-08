"""
Data fetcher for OHLC (open, high, low, close) candle data.
Uses yfinance by default (no API key). Finnhub is an optional fallback.
"""

import os
import requests
import pandas as pd
from datetime import datetime, timedelta

FINNHUB_CANDLE_URL = "https://finnhub.io/api/v1/stock/candle"


def _load_dotenv():
    """Load .env from project root or stock_backend/ if present (FINNHUB_API_KEY=...)."""
    for dir_path in (
        os.path.dirname(os.path.abspath(__file__)),
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ):
        env_path = os.path.join(dir_path, ".env")
        if os.path.isfile(env_path):
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip().strip('"').strip("'")
                        if k and k not in os.environ:
                            os.environ[k] = v
            break


def get_api_token():
    """Get optional Finnhub API token from environment (used only as fallback)."""
    _load_dotenv()
    return os.environ.get("FINNHUB_API_KEY") or os.environ.get("FINNHUB_TOKEN")


def _fetch_yfinance(symbol: str, days: int) -> pd.DataFrame:
    """Fetch OHLC using yfinance (no API key required)."""
    try:
        import yfinance as yf
    except ImportError:
        raise ValueError("yfinance is not installed. Run: pip install yfinance")
    sym = symbol.upper().strip()
    end = datetime.utcnow()
    start = end - timedelta(days=int(days * 1.5))
    ticker = yf.Ticker(sym)
    hist = ticker.history(start=start, end=end, interval="1d", auto_adjust=True)
    if hist is None or hist.empty or len(hist) < 2:
        raise ValueError(f"No or insufficient history for {sym}")
    hist = hist.reset_index()
    if "Date" not in hist.columns:
        raise ValueError(f"No date column for {sym}")
    hist["date"] = pd.to_datetime(hist["Date"]).dt.tz_localize(None).dt.normalize()
    df = hist[["date", "Open", "High", "Low", "Close"]].rename(
        columns={"Open": "open", "High": "high", "Low": "low", "Close": "close"}
    )
    df = df.sort_values("date").drop_duplicates(subset=["date"]).tail(days).reset_index(drop=True)
    return df


def _fetch_finnhub(symbol: str, days: int, token: str) -> pd.DataFrame:
    """Fetch OHLC from Finnhub (requires API key)."""
    to_time = datetime.utcnow()
    from_time = to_time - timedelta(days=int(days * 1.5))
    from_ts = int(from_time.timestamp())
    to_ts = int(to_time.timestamp())
    params = {
        "symbol": symbol.upper(),
        "resolution": "D",
        "from": from_ts,
        "to": to_ts,
        "token": token,
    }
    response = requests.get(FINNHUB_CANDLE_URL, params=params, timeout=30)
    if response.status_code == 403:
        raise ValueError("Finnhub returned 403 (forbidden). Use yfinance or check your API key/plan.")
    response.raise_for_status()
    data = response.json()
    if data.get("s") != "ok" or not data.get("t"):
        raise ValueError(f"No candle data for {symbol}. Finnhub free tier may limit history.")
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(data["t"], unit="s").dt.normalize(),
            "open": data["o"],
            "high": data["h"],
            "low": data["l"],
            "close": data["c"],
        }
    )
    df = df.sort_values("date").drop_duplicates(subset=["date"]).tail(days).reset_index(drop=True)
    return df


def fetch_ohlc(symbol: str, days: int = 180, token: str = None) -> pd.DataFrame:
    """
    Fetch daily OHLC data for the past `days` calendar days.
    Uses yfinance first (no API key). Falls back to Finnhub only if yfinance fails
    and FINNHUB_API_KEY or FINNHUB_TOKEN is set.
    """
    sym = (symbol or "").upper().strip()
    if not sym:
        raise ValueError("Symbol is required")
    err = None
    try:
        return _fetch_yfinance(sym, days)
    except Exception as e:
        err = e
    token = token or get_api_token()
    if token:
        try:
            return _fetch_finnhub(sym, days, token)
        except Exception:
            pass
    raise err
