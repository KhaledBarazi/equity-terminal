"""Analyst forecasts, earnings preview scenarios, and a check of how accurate analysts have been."""
import numpy as np
import pandas as pd
import yfinance as yf

from terminal import data


def fetch(ticker):
    """Each part is optional: Yahoo may refuse some of them."""
    t = yf.Ticker(ticker)
    calls = {
        "targets": lambda: t.analyst_price_targets,
        "ratings": lambda: t.recommendations_summary,
        "eps": lambda: t.earnings_estimate,
        "revenue": lambda: t.revenue_estimate,
        "earnings": lambda: t.get_earnings_dates(limit=28),
        "history": lambda: t.upgrades_downgrades,
        # split-adjusted but not dividend-adjusted, so it is comparable with price targets
        "prices": lambda: t.history(period="6y", auto_adjust=False)["Close"],
        "splits": lambda: t.splits,
    }
    out = {}
    for name, call in calls.items():
        try:
            value = data.retry(call)
            out[name] = value if value is not None and len(value) else None
        except Exception:
            out[name] = None
    if all(v is None for k, v in out.items() if k not in ("prices", "splits")):
        raise ValueError("Yahoo sent no analyst data")  # keeps an empty result out of the cache
    return out


def _naive(x):
    x = x.copy()
    if getattr(x.index, "tz", None) is not None:
        x.index = x.index.tz_localize(None)
    return x.sort_index()


def scenarios(price, eps_row):
    """Next fiscal year: low/average/high EPS times a P/E 15% lower/unchanged/15% higher."""
    low, avg, high = (float(eps_row[k]) for k in ("low", "avg", "high"))
    if min(low, avg, high) <= 0:
        return None
    multiple = price / avg
    rows = [("Bear", low, multiple * .85), ("Base", avg, multiple), ("Bull", high, multiple * 1.15)]
    return pd.DataFrame([{"Scenario": n, "Earnings per share": e, "P/E used": m, "Implied price": e * m,
                          "vs. today": round(e * m / price - 1, 6) + 0.0} for n, e, m in rows])


def earnings_record(earnings, prices):
    """Past reports: estimate, actual, and the first full session's price move after the news."""
    prices = _naive(prices)
    rows = []
    for when, r in earnings.dropna(subset=["EPS Estimate", "Reported EPS"]).iterrows():
        day = pd.Timestamp(when).tz_localize(None).normalize()
        # afternoon reports move the next session; morning reports move the same day
        start = prices.index.searchsorted(day, side="right" if pd.Timestamp(when).hour >= 12 else "left")
        if start < 1 or start >= len(prices):
            continue
        rows.append({"Date": day.date(), "Estimate": r["EPS Estimate"], "Actual": r["Reported EPS"],
                     "Beat": bool(r["Reported EPS"] > r["EPS Estimate"]),
                     "Price move": prices.iloc[start] / prices.iloc[start - 1] - 1})
    return pd.DataFrame(rows)


def target_record(history, prices, splits=None):
    """Every price target at least a year old, compared with what happened over the next 12 months."""
    prices = _naive(prices)
    h = _naive(history)
    h = h[h["currentPriceTarget"] > 0]
    splits = _naive(splits) if splits is not None and len(splits) else pd.Series(dtype=float)
    rows = []
    for when, r in h.iterrows():
        end = when + pd.DateOffset(years=1)
        if when < prices.index[0] or end > prices.index[-1]:
            continue
        then = prices.asof(when.normalize() - pd.Timedelta(days=1))  # last close before the call
        window = prices[when.normalize():end]
        if pd.isna(then) or window.empty:
            continue
        # prices are split-adjusted, so put old targets on the same basis
        target = r["currentPriceTarget"] / float(np.prod(splits[splits.index > when]))
        later = window.iloc[-1]
        rows.append({"firm": r.get("Firm"), "date": when, "target": target, "then": then, "later": later,
                     "direction": (target > then) == (later > then), "rose": later > then,
                     "reached": window.max() >= target if target > then else window.min() <= target,
                     "error": abs(target / later - 1), "naive": abs(then / later - 1)})
    return pd.DataFrame(rows)
