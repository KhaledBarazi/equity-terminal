"""Checks the terminal two ways: are the numbers right, and did the signals predict anything?
Run from the project folder: python tools/validate.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import ta

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terminal import data, indicators, levels  # noqa: E402

TICKERS = "AAPL MSFT NVDA AMZN JPM XOM JNJ WMT KO TSLA SHOP.TO RY.TO SPY BTC-USD ETH-USD".split()


def calculations(ticker, px):
    """Compare with the independent `ta` library (after its warm-up period)."""
    c = px.Close
    rsi_gap = (indicators.rsi(c) - ta.momentum.RSIIndicator(c, 14).rsi()).iloc[250:].abs().max()
    line, sig, _ = indicators.macd(c)
    ref = ta.trend.MACD(c)
    macd_gap = max((line - ref.macd()).iloc[250:].abs().max(), (sig - ref.macd_signal()).iloc[250:].abs().max()) / c.iloc[-1]
    return rsi_gap, macd_gap


def outcome(future, edge, unit, below):
    """After price first touches `edge`: True if it moves 1 ATR away before 1 ATR through."""
    hit = future.Low <= edge if below else future.High >= edge
    if not hit.any():
        return None
    after = future.iloc[hit.to_numpy().argmax() + 1:].head(10)  # skip the touch day: its order is unknown
    for _, bar in after.iterrows():
        broke = bar.Low <= edge - unit if below else bar.High >= edge + unit
        held = bar.High >= edge + unit if below else bar.Low <= edge - unit
        if broke:
            return False
        if held:
            return True
    return None


def zone_study(px, rng, window=250, step=20, horizon=20):
    """Walk forward: zones come only from past bars. Controls are random levels at similar distances."""
    rows = []
    for t in range(window, len(px) - horizon - 10, step):
        past, future = px.iloc[t - window:t], px.iloc[t:t + horizon + 10]
        unit, last = levels.atr(past).iloc[-1], past.Close.iloc[-1]
        found = levels.support_resistance(past) + levels.supply_demand(past)
        for z in found:
            below = z["kind"] in ("Support", "Demand")
            edge = z["high"] if below else z["low"]
            dist = (last - edge) if below else (edge - last)
            if dist <= 0:
                continue
            random_edge = last - dist * rng.uniform(.5, 1.5) * (1 if below else -1)
            for source, level in (("zone", edge), ("random", random_edge)):
                first = future.iloc[:horizon]
                touched = first.Low <= level if below else first.High >= level
                if not touched.any():
                    continue
                result = outcome(future.iloc[touched.to_numpy().argmax():], level, unit, below)
                if result is not None:
                    rows.append((z["kind"], source, result))
    return rows


def indicator_study(px, horizon=10):
    c = px.Close
    ahead = c.shift(-horizon) / c - 1
    r = indicators.rsi(c)
    line, sig, _ = indicators.macd(c)
    groups = {"All days": r.notna(), "RSI oversold": r <= 30, "RSI overbought": r >= 70,
              "MACD bullish": line > sig, "MACD bearish": line <= sig}
    out = {}
    for name, mask in groups.items():
        x = ahead[mask & ahead.notna()].iloc[35 if name.startswith("MACD") else 0:]
        out[name] = (len(x), x.sum(), (x > 0).sum())
    return out


def main():
    rng = np.random.default_rng(7)
    gaps, zones, ind = [], [], {}
    for t in TICKERS:
        px = data.history(t, "10y")
        gaps.append((t, *calculations(t, px)))
        zones += [(t, *row) for row in zone_study(px, rng)]
        for name, vals in indicator_study(px).items():
            ind[name] = np.add(ind.get(name, (0, 0, 0)), vals)
    g = pd.DataFrame(gaps, columns=["ticker", "rsi", "macd"])
    print(f"CALCULATIONS: {len(g)} assets. Largest RSI gap {g.rsi.max():.6f} points; largest MACD gap {g['macd'].max():.6%} of price.")
    z = pd.DataFrame(zones, columns=["ticker", "kind", "source", "held"])
    table = z.groupby(["kind", "source"]).held.agg(["mean", "size"])
    print("\nZONES: share that held (moved 1 ATR away before 1 ATR through)")
    print(table.to_string(float_format=lambda v: f"{v:.3f}"))
    per = z.groupby(["ticker", "source"]).held.mean().unstack()
    diff = per["zone"] - per["random"]
    print(f"\nAll zones {z[z.source == 'zone'].held.mean():.1%} vs random {z[z.source == 'random'].held.mean():.1%}; "
          f"average per-asset edge {diff.mean():+.1%} (std. error {diff.std() / len(diff) ** .5:.1%}); zones ahead on {(diff > 0).sum()}/{len(diff)} assets")
    print("\nINDICATORS: price change over the next 10 bars")
    for name, (n, total, wins) in ind.items():
        print(f"{name:16s} n={int(n):6d} average {total / n:+.2%}  rose {wins / n:.1%}")


if __name__ == "__main__":
    main()
