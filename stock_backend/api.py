"""
REST API for stock data and predictions. Run with: uvicorn stock_backend.api:app --reload
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

try:
    import yfinance as yf
except ImportError:
    yf = None

# Import from same package (works when run as stock_backend.api or from stock_backend dir)
try:
    from .test import get_current_price
    from .predict import predict as get_prediction
    from . import db as stock_db
except ImportError:
    from test import get_current_price
    from predict import predict as get_prediction
    import db as stock_db

app = FastAPI(title="Stock API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Only used to seed the database when it is empty (first run)
SEED_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META"]


def _load_dotenv():
    """Load .env from stock_backend or project root (e.g. GEMINI_API_KEY)."""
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


class StockSummary(BaseModel):
    symbol: str
    current_price: float
    change_percent: float | None
    prediction: str | None
    probability_up: float | None


class StockDetail(BaseModel):
    symbol: str
    current_price: float
    change_percent: float | None
    prediction: str
    probability_up: float


def _get_price_and_change(symbol: str) -> tuple[float, float | None]:
    """Return (current_price, change_percent). change_percent is None if unavailable."""
    if not yf:
        raise HTTPException(status_code=503, detail="yfinance not installed")
    ticker = yf.Ticker(symbol.upper())
    try:
        info = ticker.fast_info
        price = float(getattr(info, "last_price", None) or 0)
        prev = getattr(info, "previous_close", None)
        if price and prev and prev != 0:
            change_pct = round((price - prev) / prev * 100, 2)
            return price, change_pct
    except Exception:
        pass
    hist = ticker.history(period="5d")
    if hist.empty or len(hist) < 2:
        return get_current_price(symbol), None
    close = hist["Close"]
    price = float(close.iloc[-1])
    prev = float(close.iloc[-2])
    change_pct = round((price - prev) / prev * 100, 2) if prev else None
    return price, change_pct


def _to_dict(model_instance) -> dict:
    """Pydantic v1 uses .dict(), v2 uses .model_dump()."""
    fn = getattr(model_instance, "model_dump", None) or getattr(model_instance, "dict", None)
    return fn() if fn else {}


def _save_stocks_to_db(items: list[StockSummary]) -> None:
    """Persist stock data to MongoDB (no-op if db unavailable)."""
    try:
        stock_db.save_stocks_bulk([_to_dict(i) for i in items])
    except Exception:
        pass


def _docs_to_summaries(docs: list[dict]) -> list[StockSummary]:
    return [
        StockSummary(
            symbol=d.get("symbol", ""),
            current_price=d.get("current_price", 0),
            change_percent=d.get("change_percent"),
            prediction=d.get("prediction"),
            probability_up=d.get("probability_up"),
        )
        for d in docs
    ]


def _seed_db_if_empty() -> None:
    """If database has no stocks, fetch SEED_SYMBOLS live and save them."""
    try:
        existing = stock_db.get_all_stocks(symbols=None)
        if existing:
            return
        for symbol in SEED_SYMBOLS:
            try:
                price, change_pct = _get_price_and_change(symbol)
                pred_result = get_prediction(symbol)
                detail = StockDetail(
                    symbol=symbol,
                    current_price=round(price, 2),
                    change_percent=change_pct,
                    prediction=pred_result["prediction"],
                    probability_up=pred_result["probability_up"],
                )
                stock_db.save_stock(symbol, _to_dict(detail))
            except Exception:
                pass
    except Exception:
        pass


@app.get("/api/stocks", response_model=list[StockSummary])
def list_stocks():
    """
    Return all stocks stored in the database (home page list). No hardcoded symbols.
    If the database is empty, seeds it with a few symbols once, then returns from DB.
    """
    try:
        _seed_db_if_empty()
        docs = stock_db.get_all_stocks(symbols=None)
        return _docs_to_summaries(docs)
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/stock/{symbol}", response_model=StockDetail)
def get_stock(symbol: str, from_db: bool = False):
    """
    Single stock: price, change %, and prediction.
    If from_db=true, return latest stored snapshot from MongoDB when available.
    """
    symbol = (symbol or "").upper().strip()
    if not symbol:
        raise HTTPException(status_code=400, detail="Symbol is required")

    if from_db:
        try:
            d = stock_db.get_stock(symbol)
            if d and d.get("prediction") is not None:
                return StockDetail(
                    symbol=symbol,
                    current_price=d.get("current_price", 0),
                    change_percent=d.get("change_percent"),
                    prediction=d["prediction"],
                    probability_up=d.get("probability_up", 0),
                )
        except Exception:
            pass

    try:
        price, change_pct = _get_price_and_change(symbol)
        pred_result = get_prediction(symbol)
        detail = StockDetail(
            symbol=symbol,
            current_price=round(price, 2),
            change_percent=change_pct,
            prediction=pred_result["prediction"],
            probability_up=pred_result["probability_up"],
        )
        try:
            stock_db.save_stock(symbol, _to_dict(detail))
        except Exception:
            pass
        return detail
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Could not load stock data: {e}")


@app.delete("/api/stock/{symbol}")
def delete_stock(symbol: str):
    """Remove a stock from the database. It will no longer appear in the list or search."""
    symbol = symbol.upper().strip()
    try:
        removed = stock_db.delete_stock(symbol)
        if not removed:
            raise HTTPException(status_code=404, detail=f"No stored data for {symbol}")
        return {"ok": True, "symbol": symbol}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/search", response_model=list[StockSummary])
def search_stocks(q: str = ""):
    """
    Search stocks in the database by symbol. Returns only what is stored in the DB (no hardcoded list).
    """
    q = (q or "").strip()
    try:
        docs = stock_db.search_stocks(q, limit=20)
        return _docs_to_summaries(docs)
    except Exception:
        return []


class AddStockRequest(BaseModel):
    symbol: str


@app.post("/api/stocks", response_model=StockDetail)
def add_stock(body: AddStockRequest):
    """
    Add a stock by symbol: fetch live data and prediction, save to database, return the stored data.
    Use this to add any symbol to your list; it will then appear on the home page (from DB).
    """
    symbol = (body.symbol or "").upper().strip()
    if not symbol:
        raise HTTPException(status_code=400, detail="Symbol is required")
    try:
        price, change_pct = _get_price_and_change(symbol)
        pred_result = get_prediction(symbol)
        detail = StockDetail(
            symbol=symbol,
            current_price=round(price, 2),
            change_percent=change_pct,
            prediction=pred_result["prediction"],
            probability_up=pred_result["probability_up"],
        )
        stock_db.save_stock(symbol, _to_dict(detail))
        return detail
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Could not add stock: {e}")


@app.get("/api/stocks/db", response_model=list[StockSummary])
def list_stocks_from_db():
    """Return all stocks in the database (no seeding). Useful for inspecting DB."""
    try:
        docs = stock_db.get_all_stocks(symbols=None)
        return _docs_to_summaries(docs)
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/stock/{symbol}/db", response_model=StockDetail)
def get_stock_from_db(symbol: str):
    """Return stock data only from the database. 404 if not found."""
    symbol = symbol.upper().strip()
    d = stock_db.get_stock(symbol)
    if not d:
        raise HTTPException(status_code=404, detail=f"No stored data for {symbol}. Fetch it live from the main stock endpoint first.")
    pred = d.get("prediction")
    prob = d.get("probability_up")
    if pred is None:
        pred = "UP"
    if prob is None:
        prob = 0.5
    return StockDetail(
        symbol=symbol,
        current_price=d.get("current_price", 0),
        change_percent=d.get("change_percent"),
        prediction=pred,
        probability_up=float(prob),
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
