"""Market data from Yahoo Finance (unofficial API, quotes may be delayed)."""
import pandas as pd
import yfinance as yf


def _row(frame, *names):
    """First matching statement line, newest period first; None if absent."""
    if frame is None or frame.empty:
        return None
    for name in names:
        if name in frame.index:
            s = frame.loc[name].dropna().sort_index(ascending=False)
            if len(s):
                return s.astype(float)
    return None


def company(ticker):
    t = yf.Ticker(ticker)
    info = t.info or {}
    if not (info.get("longName") or info.get("shortName")):
        raise ValueError(f"No company data for '{ticker}'. Check the symbol (e.g. AAPL, SHOP.TO) and your connection.")
    return drop_mixed_currency(info)


def drop_mixed_currency(info):
    """Yahoo's EV multiples can divide trading-currency EV by reporting-currency earnings."""
    a, b = info.get("currency"), info.get("financialCurrency")
    if a and b and a != b:
        return {**info, "enterpriseToEbitda": None, "enterpriseToRevenue": None}
    return info


def history(ticker, period="5y"):
    h = yf.Ticker(ticker).history(period=period, auto_adjust=True)
    if h.empty:
        raise ValueError(f"No price history for '{ticker}'.")
    h.index = h.index.tz_localize(None).normalize()
    return h


def statements(ticker):
    t = yf.Ticker(ticker)
    return {"income": t.income_stmt, "balance": t.balance_sheet, "cash": t.cashflow}


def fcf_history(stm):
    fcf = _row(stm["cash"], "Free Cash Flow")
    if fcf is not None:
        return fcf
    cfo = _row(stm["cash"], "Operating Cash Flow")
    capex = _row(stm["cash"], "Capital Expenditure")  # reported as negative
    if cfo is None or capex is None:
        return None
    return (cfo + capex).dropna().sort_index(ascending=False)


def revenue_history(stm):
    return _row(stm["income"], "Total Revenue", "Operating Revenue")


def news(ticker, limit=10):
    out = []
    for item in (yf.Ticker(ticker).news or [])[:limit]:
        c = item.get("content", item)
        url = (c.get("canonicalUrl") or {}).get("url") or c.get("link")
        title = c.get("title")
        if title:
            out.append({
                "title": title,
                "url": url,
                "source": (c.get("provider") or {}).get("displayName") or c.get("publisher", ""),
                "date": str(c.get("pubDate", ""))[:10],
                "summary": c.get("summary", ""),
            })
    return out
