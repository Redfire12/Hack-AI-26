"""
Feature engineering for OHLC data.
Builds features and target label for the stock direction prediction model.
"""
from __future__ import annotations

import pandas as pd
import numpy as np


# Column names used by the model (must match in training and prediction)
FEATURE_COLUMNS = [
    "daily_return",
    "range",
    "return_5d",
    "return_10d",
    "volatility_10d",
    "moving_average_5",
    "moving_average_10",
]


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add feature columns to an OHLC DataFrame (open, high, low, close).
    Requires at least 10 rows for rolling features to be defined.

    Args:
        df: DataFrame with columns open, high, low, close (and optionally date).

    Returns:
        Same DataFrame with additional feature columns.
    """
    df = df.copy()

    # daily_return = (close - open) / open
    df["daily_return"] = (df["close"] - df["open"]) / df["open"].replace(0, np.nan)

    # range = high - low
    df["range"] = df["high"] - df["low"]

    # 5-day return = percent change of close over last 5 days
    df["return_5d"] = df["close"].pct_change(periods=5)

    # 10-day return = percent change of close over last 10 days
    df["return_10d"] = df["close"].pct_change(periods=10)

    # volatility_10d = standard deviation of close over the last 10 days
    df["volatility_10d"] = df["close"].rolling(window=10).std()

    # moving_average_5 = average of last 5 closing prices
    df["moving_average_5"] = df["close"].rolling(window=5).mean()

    # moving_average_10 = average of last 10 closing prices
    df["moving_average_10"] = df["close"].rolling(window=10).mean()

    return df


def add_target(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add target label for next-day direction.
    target = 1 if next day's close > today's close, else 0.

    Args:
        df: DataFrame with a 'close' column (and usually with features already added).

    Returns:
        Same DataFrame with 'target' column. Last row has no next day, so target is NaN there.
    """
    df = df.copy()
    next_close = df["close"].shift(-1)
    df["target"] = (next_close > df["close"]).astype(float)
    # Last row: no next day, so we leave it NaN (dropped when training)
    return df


def build_training_data(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """
    Build feature matrix X and target vector y for training.
    Drops rows where any feature or target is NaN (e.g. first 10 rows, last row).

    Args:
        df: OHLC DataFrame with features and target already added.

    Returns:
        (X, y): Feature DataFrame and target Series with aligned index.
    """
    df = add_features(add_target(df))
    usable = df[FEATURE_COLUMNS + ["target"]].dropna()
    X = usable[FEATURE_COLUMNS]
    y = usable["target"].astype(int)
    return X, y


def get_prediction_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build features for the last row only (for prediction).
    Use this when you have no "next day" and only want to predict tomorrow.

    Args:
        df: OHLC DataFrame (will get features added).

    Returns:
        Single-row DataFrame with FEATURE_COLUMNS, or empty if not enough history.
    """
    df = add_features(df)
    last = df[FEATURE_COLUMNS].dropna()
    if last.empty:
        return pd.DataFrame(columns=FEATURE_COLUMNS)
    return last.tail(1)
