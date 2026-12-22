"""Market data from Yahoo Finance (unofficial API, quotes may be delayed)."""
import time

import pandas as pd
import yfinance as yf
from yfinance.exceptions import YFRateLimitError


def retry(call, waits=(2, 5)):
    """Try again after a short pause when Yahoo rate limits us."""
    for wait in waits:
        try:
            return call()
        except YFRateLimitError:
            time.sleep(wait)
    return call()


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


def company(ticker, waits=(1, 3, 0)):
    for wait in waits:  # Yahoo sometimes answers with nothing instead of an error
        info = retry(lambda: yf.Ticker(ticker).info) or {}
        if info.get("longName") or info.get("shortName"):
            break
        time.sleep(wait)
    else:
        raise ValueError("Yahoo sent no company details just now. Refresh in a few minutes")
    return drop_mixed_currency(info)


def drop_mixed_currency(info):
    """Yahoo's EV multiples can divide trading-currency EV by reporting-currency earnings."""
    a, b = info.get("currency"), info.get("financialCurrency")
    if a and b and a != b:
        return {**info, "enterpriseToEbitda": None, "enterpriseToRevenue": None}
    return info


def history(ticker, period="5y"):
    h = retry(lambda: yf.Ticker(ticker).history(period=period, auto_adjust=True))
    if h.empty:
        raise ValueError(f"No price history for '{ticker}'.")
    h.index = h.index.tz_localize(None).normalize()
    return h


def candles(ticker, timeframe, crypto=False):
    """OHLCV bars for '1h', '4h', '8h', '12h' or '1d'. Hourly data only goes back about two years."""
    if timeframe == "1d":
        return history(ticker, "5y")
    h = retry(lambda: yf.Ticker(ticker).history(period="730d", interval="1h", auto_adjust=True))
    if h.empty:
        raise ValueError(f"No hourly data for '{ticker}'.")
    h.index = h.index.tz_localize(None) if not crypto else h.index.tz_convert("UTC").tz_localize(None)
    return resample(h, int(timeframe[:-1]), crypto)


def resample(h, hours, crypto):
    """Combine hourly bars. Stock bars never span two sessions; crypto trades around the clock."""
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    h = h[list(agg)]
    if hours == 1:
        return h
    if crypto:
        return h.resample(f"{hours}h").agg(agg).dropna()
    stamp = pd.Series(h.index, index=h.index)
    day = h.index.normalize()
    bucket = (stamp - stamp.groupby(day).transform("first")) // pd.Timedelta(hours=hours)
    keys = [day, bucket.to_numpy()]
    out = h.groupby(keys).agg(agg)
    out.index = pd.DatetimeIndex(stamp.groupby(keys).first().to_numpy())
    return out


def statements(ticker):
    t = yf.Ticker(ticker)
    out = retry(lambda: {"income": t.income_stmt, "balance": t.balance_sheet, "cash": t.cashflow})
    if out["income"].empty and out["cash"].empty:
        raise ValueError("no statements returned")  # raising keeps the empty result out of the cache
    return out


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
