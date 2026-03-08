"""
Train a classifier (LogisticRegression or RandomForest) on OHLC-derived features
and save the model and scaler to disk for use by predict.py.
"""

import os
import sys
import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

# Add parent directory so we can import from stock_backend when run as script
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_fetcher import fetch_ohlc, get_api_token
from feature_engineering import build_training_data, FEATURE_COLUMNS


# Default symbols to train on (more data = more robust model)
DEFAULT_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "JPM", "V"]
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artifacts")
MODEL_PATH = os.path.join(MODEL_DIR, "model.joblib")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.joblib")


def load_training_data(symbols: list[str], days: int = 180) -> tuple[pd.DataFrame, pd.Series]:
    """
    Fetch OHLC for each symbol, build features and target, combine into one dataset.

    Args:
        symbols: List of ticker symbols.
        days: Number of days of history per symbol.

    Returns:
        (X, y): Feature matrix and target vector.
    """
    token = get_api_token()
    X_list = []
    y_list = []

    for symbol in symbols:
        try:
            df = fetch_ohlc(symbol, days=days, token=token)
            if len(df) < 15:
                print(f"  Skip {symbol}: not enough rows ({len(df)})")
                continue
            X, y = build_training_data(df)
            if len(X) == 0:
                print(f"  Skip {symbol}: no valid rows after feature build")
                continue
            X_list.append(X)
            y_list.append(y)
            print(f"  {symbol}: {len(X)} samples")
        except Exception as e:
            print(f"  Skip {symbol}: {e}")

    if not X_list:
        raise ValueError("No data collected from any symbol. Check API key and symbols.")

    X = pd.concat(X_list, axis=0, ignore_index=True)
    y = pd.concat(y_list, axis=0, ignore_index=True)
    return X, y


def train(
    symbols: list[str] = None,
    days: int = 180,
    model_type: str = "logistic",
    test_size: float = 0.2,
    random_state: int = 42,
):
    """
    Load data, train model, save model and scaler.

    Args:
        symbols: Ticker symbols to fetch (default DEFAULT_SYMBOLS).
        days: Days of history per symbol.
        model_type: 'logistic' or 'random_forest'.
        test_size: Fraction for holdout evaluation (optional).
        random_state: For reproducibility.
    """
    symbols = symbols or DEFAULT_SYMBOLS
    print("Fetching data and building features...")
    X, y = load_training_data(symbols, days=days)

    # Scale features (required for LogisticRegression; helps RandomForest too)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Optional: train/test split for quick evaluation
    X_train, X_test, y_train, y_test = train_test_split(
        X_scaled, y, test_size=test_size, random_state=random_state, stratify=y
    )

    if model_type == "random_forest":
        model = RandomForestClassifier(n_estimators=100, random_state=random_state, max_depth=10)
    else:
        model = LogisticRegression(random_state=random_state, max_iter=1000)

    model.fit(X_train, y_train)
    train_acc = model.score(X_train, y_train)
    test_acc = model.score(X_test, y_test)
    print(f"Train accuracy: {train_acc:.4f}, Test accuracy: {test_acc:.4f}")

    # Save scaler and model (fit on full dataset for production use)
    X_full = scaler.fit_transform(X)
    model.fit(X_full, y)

    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)
    print(f"Model and scaler saved to {MODEL_DIR}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Train stock direction model")
    parser.add_argument("--symbols", nargs="+", default=DEFAULT_SYMBOLS, help="Ticker symbols")
    parser.add_argument("--days", type=int, default=180, help="Days of history per symbol")
    parser.add_argument("--model", choices=["logistic", "random_forest"], default="logistic")
    args = parser.parse_args()
    train(symbols=args.symbols, days=args.days, model_type=args.model)
