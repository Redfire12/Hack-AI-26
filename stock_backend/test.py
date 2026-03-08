"""
Get and print the current (latest) stock price for a given symbol.
Uses yfinance (no API key required).
"""

import sys

try:
    import yfinance as yf
except ImportError:
    print("Install yfinance: pip install yfinance")
    sys.exit(1)


def get_current_price(symbol: str) -> float:
    """
    Return the current/latest price for a stock ticker.
    Uses the most recent close from history; for pre/post market, yfinance may return last close.
    """
    ticker = yf.Ticker(symbol.upper())
    # Prefer fast_info for speed; fall back to last close from history
    try:
        info = ticker.fast_info
        if hasattr(info, "last_price") and info.last_price is not None:
            return float(info.last_price)
    except Exception:
        pass
    hist = ticker.history(period="5d")
    if hist.empty:
        raise ValueError(f"No price data for {symbol}. Check the ticker symbol.")
    return float(hist["Close"].iloc[-1])


def main():
    if len(sys.argv) > 1:
        symbol = sys.argv[1].strip()
    else:
        symbol = input("Enter stock symbol (e.g. AAPL): ").strip()
    if not symbol:
        print("No symbol provided.")
        sys.exit(1)
    try:
        price = get_current_price(symbol)
        print(f"{symbol.upper()}: ${price:.2f}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
