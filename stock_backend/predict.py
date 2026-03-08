"""
Load trained model and scaler, fetch latest OHLC for a ticker,
compute features, and return a JSON prediction (UP/DOWN and probability_up).
If no saved model exists, trains on the requested ticker's data first, then predicts.
"""

import os
import sys
import json
import joblib
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

# Add parent so imports work when run as script
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_fetcher import fetch_ohlc
from feature_engineering import get_prediction_features, build_training_data, FEATURE_COLUMNS


MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts")
MODEL_PATH = os.path.join(MODEL_DIR, "model.joblib")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.joblib")


def load_model_and_scaler():
    """Load persisted model and scaler from artifacts/. Returns None, None if not found."""
    if not os.path.isfile(MODEL_PATH) or not os.path.isfile(SCALER_PATH):
        return None, None
    return joblib.load(MODEL_PATH), joblib.load(SCALER_PATH)


def train_and_save_for_symbol(symbol: str):
    """
    Fetch 180 days for symbol, build features and target, train LogisticRegression,
    save model and scaler to artifacts/. Used when no pre-trained model exists.
    """
    df = fetch_ohlc(symbol, days=180)
    if len(df) < 15:
        raise ValueError(f"Not enough data for {symbol} (need at least 15 days, got {len(df)})")
    X, y = build_training_data(df)
    if len(X) < 10:
        raise ValueError(f"Not enough valid rows for {symbol} after feature build")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    model = LogisticRegression(random_state=42, max_iter=1000)
    model.fit(X_scaled, y)
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)
    return model, scaler


def predict(symbol: str) -> dict:
    """
    Fetch 180 days of OHLC for symbol, compute features for last day, predict next-day direction.
    If no saved model exists, trains on this symbol's data first, then predicts.
    Uses yfinance (no API key required); Finnhub is optional fallback if key is set.

    Args:
        symbol: Stock ticker (e.g. 'AAPL').

    Returns:
        Dict with keys: symbol, prediction ("UP" or "DOWN"), probability_up.
    """
    model, scaler = load_model_and_scaler()
    if model is None or scaler is None:
        # No pre-trained model: train on this symbol's history, then predict
        model, scaler = train_and_save_for_symbol(symbol)

    df = fetch_ohlc(symbol, days=180)
    if len(df) < 11:
        raise ValueError(
            f"Not enough data for {symbol} (got {len(df)} days). Need at least 11."
        )

    X_last = get_prediction_features(df)
    if X_last.empty:
        raise ValueError(f"Could not compute features for {symbol} (not enough history).")

    # Ensure column order matches training
    X_last = X_last[FEATURE_COLUMNS]
    X_scaled = scaler.transform(X_last)

    pred = model.predict(X_scaled)[0]
    # probability for class 1 (UP)
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X_scaled)[0, 1]
    else:
        proba = float(pred)

    return {
        "symbol": symbol.upper(),
        "prediction": "UP" if pred == 1 else "DOWN",
        "probability_up": round(float(proba), 4),
    }


def main():
    """Read ticker from command line, run prediction, print JSON."""
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: python predict.py <TICKER>"}, indent=2))
        sys.exit(1)

    symbol = sys.argv[1].strip()
    try:
        result = predict(symbol)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(json.dumps({"error": str(e), "symbol": symbol.upper()}, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
