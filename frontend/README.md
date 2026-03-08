# Stock Dashboard Frontend

React app for viewing stock prices and next-day predictions. Talks to the Python API (port 8000).

## Setup

```bash
npm install
```

## Run

```bash
npm run dev
```

Open http://localhost:3000. Start the API first (from project root: `uvicorn stock_backend.api:app --reload --port 8000`).

## Build

```bash
npm run build
npm run preview   # serve build
```
