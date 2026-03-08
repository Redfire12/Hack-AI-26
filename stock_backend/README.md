# Stock direction prediction backend

Predicts whether a stock will go **UP** or **DOWN** tomorrow using OHLC data from the Finnhub API and a simple ML model (Logistic Regression or Random Forest).

## Setup

1. **Python 3.8+** and install dependencies (e.g. from project root: `pip install -r requirements.txt`). Uses: `requests`, `pandas`, `numpy`, `scikit-learn`, `yfinance`, `fastapi`, `uvicorn`, etc.

2. **AI summary (optional):** For stock-by-stock and overall AI overview, set **Claude** (preferred) or **Gemini**:
   - **Claude:** `pip install anthropic`, then set `ANTHROPIC_API_KEY` in `.env` ([Anthropic Console](https://console.anthropic.com/)).
   - **Gemini:** `pip install google-generativeai`, then set `GEMINI_API_KEY` in `.env` ([Google AI Studio](https://aistudio.google.com/app/apikey)).

3. **Finnhub API key** (optional, fallback for OHLC; free at [finnhub.io](https://finnhub.io/)):
   ```bash
   export FINNHUB_API_KEY=your_key_here
   ```

## Usage

### 1. Train the model (once)

From the project root:

```bash
cd stock_backend
python train_model.py
```

Optional arguments:

- `--symbols AAPL MSFT GOOGL` — symbols to train on (default: AAPL, MSFT, GOOGL, AMZN, META, NVDA, JPM, V)
- `--days 180` — days of history per symbol (default: 180)
- `--model logistic` or `--model random_forest`

This writes `artifacts/model.joblib` and `artifacts/scaler.joblib`.

### 2. Get a prediction

```bash
cd stock_backend
python predict.py AAPL
```

Example output:

```json
{
  "symbol": "AAPL",
  "prediction": "UP",
  "probability_up": 0.72
}
```

## Module overview

| File | Role |
|------|------|
| `data_fetcher.py` | Finnhub `/stock/candle` calls; returns OHLC DataFrame. |
| `feature_engineering.py` | Builds features (daily return, range, 5/10d returns, volatility, MAs) and target (next day up/down). |
| `train_model.py` | Fetches data for several symbols, trains classifier, saves model and scaler. |
| `predict.py` | Loads model, fetches latest 180 days for a ticker, returns JSON with prediction and probability_up. |

## Features used

- `daily_return` = (close - open) / open  
- `range` = high - low  
- `return_5d` / `return_10d` = percent change of close over last 5 / 10 days  
- `volatility_10d` = standard deviation of close over last 10 days  
- `moving_average_5` / `moving_average_10` = average of last 5 / 10 closing prices  

**Target:** 1 if next day’s close > today’s close, else 0.

---

## API and frontend

A REST API and React frontend are available for viewing stock data and predictions in the browser.

### Run the API

From the **project root** (Hack-AI-26):

```bash
source .venv/bin/activate
uvicorn stock_backend.api:app --reload --port 8000
```

Or from inside `stock_backend`:

```bash
python api.py
```

Endpoints:

- `GET /api/stocks` — all stocks from DB (home page list).
- `GET /api/stock/{symbol}` — single stock details and prediction.
- `GET /api/search?q=aapl` — search stocks in DB.
- `POST /api/stocks` — add a stock by symbol (body: `{"symbol": "NVDA"}`).
- `DELETE /api/stock/{symbol}` — remove a stock from the DB.
- `GET /api/summary` — AI-generated stock-by-stock overview and overall description (Claude if `ANTHROPIC_API_KEY` is set, else Gemini). Set `ANTHROPIC_API_KEY` at [Anthropic Console](https://console.anthropic.com/) and/or `GEMINI_API_KEY` at [Google AI Studio](https://aistudio.google.com/app/apikey).

### Database (MongoDB)

Stock data is stored in MongoDB whenever the API fetches live data (from yfinance and the prediction model).

- **Database:** `stock_app`  
- **Collection:** `stock_snapshots` (latest snapshot per symbol); `stock_history` (optional time series).
- **Connection:** Set `MONGODB_URI` (default: `mongodb://localhost:27017/`). MongoDB must be running.
- **Behaviour:** Each successful `/api/stocks` and `/api/stock/{symbol}` response is written to the DB. Use `?from_db=true` to serve cached data from the DB instead of calling the market/predict pipeline.

### Run the frontend

From the **project root**:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The app shows main stock data on the home page and lets you search for and select stocks to view details and predictions. Ensure the API is running on port 8000 so the frontend proxy can reach it.
