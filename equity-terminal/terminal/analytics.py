"""Risk statistics and a no-look-ahead moving-average backtest."""
import numpy as np
import pandas as pd

DAYS = 252


def risk_stats(close, bench, rf=0.043, days=DAYS):
    px = pd.concat([close, bench], axis=1, join="inner").dropna()
    px.columns = ["a", "b"]
    r = px.pct_change().dropna()
    a, b = r["a"], r["b"]
    years = len(a) / days
    cagr = (px["a"].iloc[-1] / px["a"].iloc[0]) ** (1 / years) - 1
    excess = a - rf / days
    downside = np.sqrt((np.minimum(excess, 0) ** 2).mean())
    beta = a.cov(b) / b.var()
    var95 = -a.quantile(0.05)
    return {"CAGR": cagr, "Volatility": a.std() * np.sqrt(days),
            "Sharpe": excess.mean() / a.std() * np.sqrt(days),
            "Sortino": excess.mean() / downside * np.sqrt(days) if downside else np.nan,
            "Max drawdown": drawdown(px["a"]).min(), "Beta": beta,
            "Alpha (ann.)": (excess.mean() - beta * (b - rf / days).mean()) * days,
            "1-day VaR 95%": var95, "1-day CVaR 95%": -a[a <= -var95].mean()}


def drawdown(series):
    return series / series.cummax() - 1


def backtest(close, fast=50, slow=200, cost_bps=5):
    """Long when fast SMA > slow SMA, else cash. Signals trade the NEXT day."""
    if fast >= slow:
        raise ValueError("Fast window must be shorter than slow window.")
    if len(close) <= slow + 1:
        raise ValueError("Not enough history for these windows.")
    signal = (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(float)
    position = signal.shift(1).fillna(0)
    ret = close.pct_change().fillna(0)
    costs = position.diff().abs().fillna(0) * cost_bps / 10_000
    out = pd.DataFrame({"Strategy": position * ret - costs, "Buy & hold": ret}).iloc[slow:]
    return (1 + out).cumprod()
