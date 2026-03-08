"""
MongoDB storage for stock data. Uses database 'stock_app', collection 'stock_snapshots'.
Set MONGODB_URI for connection (default: mongodb://localhost:27017/).
"""

import os
from datetime import datetime, timezone

try:
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError
except ImportError:
    MongoClient = None
    PyMongoError = Exception

DB_NAME = "stock_app"
COLLECTION_NAME = "stock_snapshots"
# Optional: store full history in a second collection
HISTORY_COLLECTION_NAME = "stock_history"


def _get_uri():
    return os.environ.get("MONGODB_URI") or "mongodb://localhost:27017/"


def get_collection(history: bool = False):
    """Return the MongoDB collection for stock data. Raises if pymongo not installed or connection fails."""
    if MongoClient is None:
        raise RuntimeError("pymongo is not installed. pip install pymongo")
    client = MongoClient(_get_uri(), serverSelectionTimeoutMS=5000)
    db = client[DB_NAME]
    return db[HISTORY_COLLECTION_NAME if history else COLLECTION_NAME]


def save_stock(symbol: str, data: dict) -> None:
    """
    Upsert one stock snapshot by symbol. Adds updated_at (UTC).
    data: current_price, change_percent (optional), prediction (optional), probability_up (optional).
    """
    coll = get_collection()
    doc = {
        "symbol": symbol.upper(),
        "current_price": data.get("current_price", 0),
        "change_percent": data.get("change_percent"),
        "prediction": data.get("prediction"),
        "probability_up": data.get("probability_up"),
        "updated_at": datetime.now(timezone.utc),
    }
    coll.update_one(
        {"symbol": doc["symbol"]},
        {"$set": doc},
        upsert=True,
    )
    # Optionally append to history for time-series
    try:
        hist = get_collection(history=True)
        hist.insert_one({**doc})
    except Exception:
        pass


def save_stocks_bulk(items: list[dict]) -> None:
    """Upsert multiple stock snapshots. Each item must have 'symbol' and price/prediction fields."""
    if not items:
        return
    coll = get_collection()
    now = datetime.now(timezone.utc)
    for item in items:
        symbol = (item.get("symbol") or "").upper()
        if not symbol:
            continue
        doc = {
            "symbol": symbol,
            "current_price": item.get("current_price", 0),
            "change_percent": item.get("change_percent"),
            "prediction": item.get("prediction"),
            "probability_up": item.get("probability_up"),
            "updated_at": now,
        }
        coll.update_one({"symbol": symbol}, {"$set": doc}, upsert=True)


def get_stock(symbol: str) -> dict | None:
    """Return the latest stored snapshot for a symbol, or None."""
    coll = get_collection()
    doc = coll.find_one({"symbol": symbol.upper()})
    if not doc:
        return None
    doc.pop("_id", None)
    return doc


def delete_stock(symbol: str) -> bool:
    """Remove the stock snapshot for this symbol from the collection. Returns True if a document was deleted."""
    coll = get_collection()
    result = coll.delete_one({"symbol": symbol.upper()})
    return result.deleted_count > 0


def get_all_stocks(symbols: list[str] | None = None) -> list[dict]:
    """
    Return latest snapshot for each symbol. If symbols is given, filter to those; else return all in collection.
    """
    coll = get_collection()
    query = {"symbol": {"$in": [s.upper() for s in symbols]}} if symbols else {}
    cursor = coll.find(query).sort("updated_at", -1)
    # Dedupe by symbol (keep latest)
    seen = set()
    out = []
    for doc in cursor:
        s = doc.get("symbol")
        if s and s not in seen:
            seen.add(s)
            doc.pop("_id", None)
            out.append(doc)
    return out


def search_stocks(query: str, limit: int = 20) -> list[dict]:
    """
    Search stocks in the database by symbol (case-insensitive prefix or contains).
    Returns list of snapshot docs (symbol, current_price, change_percent, prediction, probability_up, updated_at).
    """
    if not query or not query.strip():
        return []
    coll = get_collection()
    q = query.strip().upper()
    cursor = coll.find({"symbol": {"$regex": f"^{q}"}}).sort("symbol", 1).limit(limit)
    out = []
    for doc in cursor:
        doc.pop("_id", None)
        out.append(doc)
    if out:
        return out
    # Fallback: symbol contains query
    cursor = coll.find({"symbol": {"$regex": q, "$options": "i"}}).sort("symbol", 1).limit(limit)
    for doc in cursor:
        doc.pop("_id", None)
        out.append(doc)
    return out


def get_history(symbol: str, limit: int = 100) -> list[dict]:
    """Return recent history records for a symbol (if history collection is used)."""
    try:
        hist = get_collection(history=True)
        cursor = hist.find({"symbol": symbol.upper()}).sort("updated_at", -1).limit(limit)
        return [{"current_price": d.get("current_price"), "updated_at": d.get("updated_at")} for d in cursor]
    except Exception:
        return []
