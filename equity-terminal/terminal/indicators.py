"""RSI and MACD, turned into plain-English readings."""
import numpy as np
import pandas as pd


def rsi(close, n=14):
    """Wilder's RSI: seeded with a simple average, then smoothed."""
    delta = close.diff().to_numpy()[1:]
    out = np.full(len(close), np.nan)
    if len(delta) >= n:
        up, down = np.clip(delta, 0, None), np.clip(-delta, 0, None)
        g, l = up[:n].mean(), down[:n].mean()
        for i in range(n, len(delta) + 1):
            if i > n:
                g, l = (g * (n - 1) + up[i - 1]) / n, (l * (n - 1) + down[i - 1]) / n
            out[i] = 50.0 if g == l == 0 else 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return pd.Series(out, index=close.index)


def macd(close, fast=12, slow=26, signal=9):
    ema = lambda s, n: s.ewm(span=n, adjust=False).mean()
    line = ema(close, fast) - ema(close, slow)
    sig = ema(line, signal)
    return line, sig, line - sig


def read_rsi(value):
    if np.isnan(value):
        return "Not enough data", "neutral", ""
    if value >= 70:
        return "Overbought", "warn", "Price has risen fast recently."
    if value <= 30:
        return "Oversold", "warn", "Price has fallen fast recently."
    return "Neutral", "neutral", "Neither stretched up nor down."


def read_macd(close):
    if len(close) < 35:
        return "Not enough data", "neutral", ""
    line, sig, hist = macd(close)
    above = line > sig
    state = above.iloc[-1]
    since = 0  # candles since the last crossover
    while since < len(above) - 1 and above.iloc[-2 - since] == state:
        since += 1
    fresh = f"Crossed {'up' if state else 'down'} {since} candle{'s' if since != 1 else ''} ago." if since < 5 else ""
    widening = abs(hist.iloc[-1]) > abs(hist.iloc[-2])
    detail = fresh or f"Momentum gap is {'widening' if widening else 'narrowing'}."
    return ("Bullish momentum", "good", detail) if state else ("Bearish momentum", "bad", detail)
