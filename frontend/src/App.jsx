import { useState, useEffect, useCallback } from 'react'
import './App.css'

const API = '/api'

function StockCard({ item, onSelect, onRemove }) {
  const isUp = item.change_percent != null && item.change_percent >= 0
  const isPredUp = item.prediction === 'UP'
  const symbol = item.symbol

  return (
    <article className="stock-card">
      <div className="stock-card__header">
        <span className="stock-card__symbol">{symbol}</span>
        {onRemove && (
          <button
            type="button"
            className="stock-card__remove"
            aria-label={`Remove ${symbol}`}
            title="Remove from list"
            onClick={(e) => {
              e.preventDefault()
              e.stopPropagation()
              onRemove(symbol)
            }}
          >
            ×
          </button>
        )}
      </div>
      <div
        className="stock-card__body"
        role="button"
        tabIndex={0}
        onClick={() => onSelect?.(symbol)}
        onKeyDown={(e) => e.key === 'Enter' && onSelect?.(symbol)}
      >
        <dl className="stock-card__fields">
          <div className="stock-card__row">
            <dt>Current price</dt>
            <dd>${item.current_price != null ? Number(item.current_price).toFixed(2) : '—'}</dd>
          </div>
          <div className="stock-card__row">
            <dt>Change %</dt>
            <dd className={item.change_percent != null ? (item.change_percent >= 0 ? 'up' : 'down') : ''}>
              {item.change_percent != null ? `${item.change_percent >= 0 ? '+' : ''}${item.change_percent}%` : '—'}
            </dd>
          </div>
          <div className="stock-card__row">
            <dt>Prediction</dt>
            <dd className={item.prediction ? (item.prediction === 'UP' ? 'up' : 'down') : ''}>
              {item.prediction ?? '—'}
            </dd>
          </div>
          <div className="stock-card__row">
            <dt>Probability up</dt>
            <dd>
              {item.probability_up != null ? `${(item.probability_up * 100).toFixed(0)}%` : '—'}
            </dd>
          </div>
        </dl>
      </div>
    </article>
  )
}

function SearchBar({ onSelect }) {
  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const q = (query || '').trim()
    if (!q) {
      setSuggestions([])
      return
    }
    const t = setTimeout(async () => {
      try {
        const res = await fetch(`${API}/search?q=${encodeURIComponent(q)}`)
        if (!res.ok) {
          setSuggestions([])
          return
        }
        const data = await res.json()
        setSuggestions(Array.isArray(data) ? data : [])
      } catch {
        setSuggestions([])
      }
    }, 150)
    return () => clearTimeout(t)
  }, [query])

  const handleSelect = (item) => {
    const symbol = typeof item === 'string' ? item : (item?.symbol ?? '')
    setQuery(symbol)
    setOpen(false)
    onSelect(symbol)
  }

  return (
    <div className="search-wrap">
      <input
        type="text"
        className="search-input"
        placeholder="Search stocks (e.g. AAPL, MSFT)..."
        value={query}
        onChange={(e) => { setQuery(e.target.value); setOpen(true) }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 200)}
      />
      {open && suggestions.length > 0 && (
        <ul className="search-suggestions">
          {suggestions.map((item) => {
            const symbol = typeof item === 'string' ? item : (item?.symbol ?? '')
            return (
              <li key={symbol}>
                <button
                  type="button"
                  className="search-suggestion-btn"
                  onMouseDown={(e) => {
                    e.preventDefault()
                    handleSelect(item)
                  }}
                >
                  {symbol}
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

function SelectedStock({ symbol, onClose }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!symbol || !symbol.trim()) return
    let cancelled = false
    setLoading(true)
    setError(null)
    fetch(`${API}/stock/${encodeURIComponent(symbol.trim())}`)
      .then(async (r) => {
        if (r.ok) return r.json()
        const errBody = await r.json().catch(() => ({}))
        const msg = errBody.detail || r.statusText
        throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg))
      })
      .then((d) => { if (!cancelled) setData(d) })
      .catch((e) => { if (!cancelled) setError(e.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [symbol])

  if (loading) return <div className="selected-card loading">Loading {symbol}...</div>
  if (error) return <div className="selected-card error">Error: {error}</div>
  if (!data) return null

  const isUp = data.change_percent != null && data.change_percent >= 0
  const isPredUp = data.prediction === 'UP'

  return (
    <div className="selected-card">
      <div className="selected-card__header">
        <span className="selected-card__symbol">{data.symbol}</span>
        <button type="button" className="selected-card__close" onClick={onClose} aria-label="Remove">×</button>
      </div>
      <dl className="selected-card__fields">
        <div className="selected-card__row">
          <dt>Current price</dt>
          <dd>${data.current_price != null ? Number(data.current_price).toFixed(2) : '—'}</dd>
        </div>
        <div className="selected-card__row">
          <dt>Change %</dt>
          <dd className={data.change_percent != null ? (isUp ? 'up' : 'down') : ''}>
            {data.change_percent != null ? `${isUp ? '+' : ''}${data.change_percent}%` : '—'}
          </dd>
        </div>
        <div className="selected-card__row">
          <dt>Prediction</dt>
          <dd className={isPredUp ? 'up' : 'down'}>{data.prediction ?? '—'}</dd>
        </div>
        <div className="selected-card__row">
          <dt>Probability up</dt>
          <dd>{data.probability_up != null ? `${(data.probability_up * 100).toFixed(0)}%` : '—'}</dd>
        </div>
      </dl>
    </div>
  )
}

export default function App() {
  const [stocks, setStocks] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [selectedSymbol, setSelectedSymbol] = useState(null)
  const [selectedList, setSelectedList] = useState([])
  const [addSymbol, setAddSymbol] = useState('')
  const [addError, setAddError] = useState(null)

  const fetchStocks = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${API}/stocks`)
      if (!res.ok) throw new Error(res.statusText)
      const data = await res.json()
      setStocks(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchStocks()
  }, [fetchStocks])

  const handleSearchSelect = (symbol) => {
    const sym = typeof symbol === 'string' ? symbol.trim() : ''
    if (sym && !selectedList.includes(sym)) {
      setSelectedList((prev) => [...prev, sym])
    }
    setSelectedSymbol(sym || null)
  }

  const removeSelected = (symbol) => {
    setSelectedList((prev) => prev.filter((s) => s !== symbol))
  }

  const handleAddStock = async () => {
    const sym = addSymbol.trim()
    if (!sym) return
    setAddError(null)
    try {
      const res = await fetch(`${API}/stocks`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symbol: sym }),
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error(err.detail || res.statusText)
      }
      setAddSymbol('')
      await fetchStocks()
    } catch (e) {
      setAddError(e.message || 'Failed to add stock')
    }
  }

  const handleRemoveStock = async (symbol) => {
    if (!symbol || !String(symbol).trim()) return
    const sym = String(symbol).trim().toUpperCase()
    setError(null)
    try {
      const res = await fetch(`${API}/stock/${encodeURIComponent(sym)}`, { method: 'DELETE' })
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        const msg = err.detail || res.statusText
        throw new Error(typeof msg === 'string' ? msg : 'Failed to remove stock')
      }
      await fetchStocks()
    } catch (e) {
      setError(e.message || 'Failed to remove stock')
    }
  }

  return (
    <div className="app">
      <header className="header">
        <h1 className="header__title">Stock Dashboard</h1>
        <p className="header__subtitle">Prices and next-day direction</p>
        <div className="header__search">
          <SearchBar onSelect={handleSearchSelect} />
        </div>
      </header>

      <main className="main">
        {selectedList.length > 0 && (
          <section className="section">
            <h2 className="section__title">Selected stocks</h2>
            <div className="selected-grid">
              {selectedList.map((sym) => (
                <SelectedStock key={sym} symbol={sym} onClose={() => removeSelected(sym)} />
              ))}
            </div>
          </section>
        )}

        <section className="section">
          <h2 className="section__title">Main stocks</h2>
          <div className="add-stock-form">
            <input
              type="text"
              className="add-stock-input"
              placeholder="Symbol (e.g. AAPL)"
              value={addSymbol}
              onChange={(e) => setAddSymbol(e.target.value.toUpperCase())}
              onKeyDown={(e) => e.key === 'Enter' && handleAddStock()}
            />
            <button type="button" className="add-stock-btn" onClick={handleAddStock}>
              Add stock
            </button>
            {addError && <p className="add-stock-error">{addError}</p>}
          </div>
          {loading && <p className="status">Loading...</p>}
          {error && <p className="status error">Error: {error}. Is the API running on port 8000?</p>}
          {!loading && !error && (
            <div className="stock-grid">
              {stocks.map((item) => (
                <StockCard
                  key={item.symbol}
                  item={item}
                  onSelect={handleSearchSelect}
                  onRemove={handleRemoveStock}
                />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
