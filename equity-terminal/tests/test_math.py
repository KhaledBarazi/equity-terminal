import numpy as np
import pandas as pd
import pytest

from terminal import analytics, valuation


def test_dcf_zero_growth_is_a_perpetuity():
    res = valuation.dcf(100, 0, 0.10, 0, net_debt=200, shares=10)
    assert res["enterprise_value"] == pytest.approx(1000)
    assert res["per_share"] == pytest.approx(80)


def test_dcf_rejects_bad_rates():
    with pytest.raises(ValueError):
        valuation.dcf(100, 0.05, 0.02, 0.03, 0, 10)


def test_reverse_dcf_round_trip():
    price = valuation.dcf(100, 0.12, 0.09, 0.025, 50, 10)["per_share"]
    assert valuation.reverse_dcf(price, 100, 0.09, 0.025, 50, 10) == pytest.approx(0.12, abs=1e-6)


def test_comps_median_ignores_negative_multiples():
    peers = pd.DataFrame({"P/E": [10, 20, -5], "EV/EBITDA": [None] * 3, "EV/Sales": [None] * 3})
    out = valuation.implied_prices({"currentPrice": 30, "trailingEps": 2}, peers)
    assert out.loc[0, "Implied price"] == 30 and out.loc[0, "Peers used"] == 2


def test_backtest_has_no_look_ahead():
    idx = pd.date_range("2024-01-01", periods=60)
    close = pd.Series(np.r_[np.full(40, 100.0), np.full(20, 200.0)], index=idx)
    eq = analytics.backtest(close, 2, 10, cost_bps=0)
    assert eq["Buy & hold"].iloc[-1] == pytest.approx(2)
    assert eq["Strategy"].iloc[-1] == pytest.approx(1)  # the jump day is not captured


def test_beta_of_benchmark_with_itself():
    idx = pd.date_range("2023-01-01", periods=300)
    s = pd.Series(100 * np.cumprod(1 + np.random.default_rng(0).normal(0, .01, 300)), index=idx)
    stats = analytics.risk_stats(s, s)
    assert stats["Beta"] == pytest.approx(1)
    assert stats["Max drawdown"] <= 0


def test_mixed_currency_multiples_are_hidden():
    from terminal import data
    info = data.drop_mixed_currency({"currency": "CAD", "financialCurrency": "USD", "enterpriseToEbitda": 122.0})
    assert info["enterpriseToEbitda"] is None


def _bars(close):
    close = pd.Series(close, index=pd.bdate_range("2025-01-01", periods=len(close)), dtype=float)
    return pd.DataFrame({"Open": close, "High": close + 1, "Low": close - 1, "Close": close})


def test_range_bound_prices_give_support_and_resistance():
    from terminal import levels
    px = _bars(100 + 10 * np.sin(np.arange(200) * 2 * np.pi / 40))
    kinds = {z["kind"] for z in levels.support_resistance(px)}
    assert kinds == {"Support", "Resistance"}


def test_uptrend_line_is_not_broken_by_closes():
    from terminal import levels
    i = np.arange(200)
    px = _bars(100 + 0.2 * i + 5 * np.sin(i * 2 * np.pi / 30))
    line = next(t for t in levels.trendlines(px) if t["kind"] == "Uptrend")
    assert line["y1"] > line["y0"] and line["y1"] <= px.Close.iloc[-1] + 2


def test_stock_candles_never_span_two_sessions():
    from terminal import data
    idx = pd.DatetimeIndex([f"2026-01-0{d} {h}:30" for d in (5, 6) for h in (9, 10, 11, 12, 13, 14, 15)])
    h = pd.DataFrame({"Open": 1.0, "High": 2.0, "Low": .5, "Close": 1.5, "Volume": 1}, index=idx)
    assert len(data.resample(h, 4, False)) == 4 and len(data.resample(h, 12, False)) == 2
    assert data.resample(h, 4, False).Volume.tolist() == [4, 3, 4, 3]


def test_search_suggests_from_first_letter():
    from terminal import search
    symbols = [s for _, s in search.suggest("A", lookup=lambda t: [])]
    assert "AAPL" in symbols and "AMZN" in symbols
    assert "BTC-USD" in [s for _, s in search.suggest("bit", lookup=lambda t: [])]


def test_rsi_extremes_and_labels():
    from terminal import indicators
    rising = pd.Series(np.arange(100.0, 160.0))
    assert indicators.rsi(rising).iloc[-1] == 100
    assert indicators.read_rsi(indicators.rsi(rising[::-1]).iloc[-1])[0] == "Oversold"
    assert indicators.read_rsi(50.0)[0] == "Neutral"


def test_macd_direction():
    from terminal import indicators
    close = pd.Series(np.r_[np.linspace(200, 100, 80), np.linspace(100, 180, 40)])
    assert indicators.read_macd(close)[0] == "Bullish momentum"
