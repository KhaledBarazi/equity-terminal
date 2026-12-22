"""Rule-based chart levels: swing pivots, support/resistance, supply/demand zones, trendlines."""
import numpy as np
import pandas as pd


def atr(px, n=14):
    prev = px["Close"].shift()
    tr = pd.concat([px["High"] - px["Low"], (px["High"] - prev).abs(), (px["Low"] - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=1).mean()


def pivots(px, width=5):
    """Positions of swing highs/lows: the extreme of `width` bars on each side."""
    h, l = px["High"].to_numpy(), px["Low"].to_numpy()
    highs, lows = [], []
    for i in range(width, len(px) - width):
        if h[i] == h[i - width:i + width + 1].max():
            highs.append(i)
        if l[i] == l[i - width:i + width + 1].min():
            lows.append(i)
    return highs, lows


def support_resistance(px, width=5, per_side=3, min_touches=2):
    """Cluster pivot prices within 1 ATR; keep the nearest levels with enough touches."""
    highs, lows = pivots(px, width)
    prices = sorted([px["High"].iloc[i] for i in highs] + [px["Low"].iloc[i] for i in lows])
    if not prices:
        return []
    tol, last = atr(px).iloc[-1], px["Close"].iloc[-1]
    groups = [[prices[0]]]
    for p in prices[1:]:
        if p - groups[-1][0] <= tol:  # measured from the group's start so zones stay narrow
            groups[-1].append(p)
        else:
            groups.append([p])
    zones = [{"low": float(min(g)), "high": float(max(g)), "touches": len(g),
              "kind": "Support" if np.mean(g) < last else "Resistance"} for g in groups if len(g) >= min_touches]
    out = []
    for kind in ("Support", "Resistance"):
        side = sorted((z for z in zones if z["kind"] == kind), key=lambda z: abs((z["low"] + z["high"]) / 2 - last))
        out += side[:per_side]
    return out


def supply_demand(px, per_side=2, impulse=1.5):
    """A small candle followed by a 3-bar move of > `impulse` ATR. Dropped once a close breaks through."""
    a = atr(px).to_numpy()
    o, h, l, c = (px[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    found = {"Demand": [], "Supply": []}
    for i in range(14, len(px) - 3):
        if abs(c[i] - o[i]) > 0.5 * a[i]:
            continue
        move = c[i + 3] - c[i]
        kind = "Demand" if move > impulse * a[i] else "Supply" if move < -impulse * a[i] else None
        if kind is None:
            continue
        after = c[i + 1:]
        if (kind == "Demand" and after.min() < l[i]) or (kind == "Supply" and after.max() > h[i]):
            continue
        z = {"low": float(l[i]), "high": float(h[i]), "start": px.index[i], "kind": kind}
        if not any(z["low"] <= y["high"] and y["low"] <= z["high"] for y in found[kind]):
            found[kind].append(z)
    last = c[-1]
    return [z for side in found.values()
            for z in sorted(side, key=lambda z: abs((z["low"] + z["high"]) / 2 - last))[:per_side]]


def trendlines(px, width=5):
    """Rising line under swing lows and falling line over swing highs, unbroken by closes, most touches."""
    highs, lows = pivots(px, width)
    close, tol, n = px["Close"].to_numpy(), atr(px).iloc[-1] * 0.5, len(px)
    out = []
    for kind, idx, col, sign in (("Uptrend", lows, "Low", 1), ("Downtrend", highs, "High", -1)):
        y, best = px[col].to_numpy(), None
        for k, i in enumerate(idx):
            for j in idx[k + 1:]:
                slope = (y[j] - y[i]) / (j - i)
                if slope * sign <= 0:
                    continue
                line = y[i] + slope * (np.arange(i, n) - i)
                if ((close[i:] - line) * sign < -tol).any():
                    continue
                touches = sum(abs(y[m] - line[m - i]) <= tol for m in idx if m >= i)
                score = (touches, j - i)
                if best is None or score > best[0]:
                    best = (score, {"kind": kind, "x0": px.index[i], "y0": float(y[i]),
                                    "x1": px.index[-1], "y1": float(line[-1]), "touches": int(touches)})
        if best:
            out.append(best[1])
    return out
