"""DCF (two-stage with growth fade), Monte Carlo, reverse DCF and comps."""
import numpy as np
import pandas as pd


def wacc(beta, market_cap, debt, rf=0.043, erp=0.05, cost_debt=0.055, tax=0.21):
    cost_equity = rf + beta * erp
    total = market_cap + debt
    return (market_cap / total) * cost_equity + (debt / total) * cost_debt * (1 - tax)


def project_fcf(fcf0, growth, terminal_growth, years=5):
    """Growth fades linearly from `growth` in year 1 to `terminal_growth` in the last year."""
    rates = np.linspace(growth, terminal_growth, years)
    return fcf0 * np.cumprod(1 + rates)


def dcf(fcf0, growth, discount, terminal_growth, net_debt, shares, years=5):
    if discount <= terminal_growth:
        raise ValueError("Discount rate must be above terminal growth.")
    if shares <= 0:
        raise ValueError("Share count must be positive.")
    flows = project_fcf(fcf0, growth, terminal_growth, years)
    factors = (1 + discount) ** np.arange(1, years + 1)
    pv_flows = float((flows / factors).sum())
    tv = flows[-1] * (1 + terminal_growth) / (discount - terminal_growth)
    pv_tv = float(tv / factors[-1])
    ev = pv_flows + pv_tv
    return {"per_share": (ev - net_debt) / shares, "enterprise_value": ev,
            "pv_flows": pv_flows, "pv_terminal": pv_tv,
            "terminal_share": pv_tv / ev if ev else float("nan"), "flows": flows}


def sensitivity(fcf0, growth, discount, tg, net_debt, shares):
    discounts = [discount + d for d in (-0.02, -0.01, 0, 0.01, 0.02)]
    tgs = [tg + d for d in (-0.01, -0.005, 0, 0.005, 0.01)]
    grid = [[dcf(fcf0, growth, r, g, net_debt, shares)["per_share"] if r > g else np.nan
             for g in tgs] for r in discounts]
    return pd.DataFrame(grid, index=[f"{r:.1%}" for r in discounts], columns=[f"{g:.1%}" for g in tgs])


def monte_carlo(fcf0, growth, discount, tg, net_debt, shares, n=5000, seed=42):
    rng = np.random.default_rng(seed)
    g = rng.normal(growth, 0.03, n)
    r = rng.normal(discount, 0.01, n)
    t = rng.triangular(tg - 0.01, tg, tg + 0.01, n)
    keep = r > t + 0.01  # drop draws where the terminal value explodes
    return np.array([dcf(fcf0, gi, ri, ti, net_debt, shares)["per_share"]
                     for gi, ri, ti in zip(g[keep], r[keep], t[keep])])


def reverse_dcf(price, fcf0, discount, tg, net_debt, shares, lo=-0.5, hi=1.0):
    """Year-1 growth the market price implies; None if outside [lo, hi]."""
    if fcf0 <= 0:
        return None
    value = lambda g: dcf(fcf0, g, discount, tg, net_debt, shares)["per_share"]
    if not value(lo) <= price <= value(hi):
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if value(mid) < price else (lo, mid)
    return (lo + hi) / 2


def comps_row(ticker, info):
    return {"Ticker": ticker, "Market cap": info.get("marketCap"),
            "P/E": info.get("trailingPE"), "Fwd P/E": info.get("forwardPE"),
            "EV/EBITDA": info.get("enterpriseToEbitda"), "EV/Sales": info.get("enterpriseToRevenue"),
            "Op. margin": info.get("operatingMargins"), "Rev. growth": info.get("revenueGrowth")}


def implied_prices(target, peers):
    """Implied share price from peer-median multiples. Negative/missing multiples are excluded."""
    price, shares = target.get("currentPrice"), target.get("impliedSharesOutstanding") or target.get("sharesOutstanding")
    net_debt = (target.get("totalDebt") or 0) - (target.get("totalCash") or 0)
    ebitda, revenue, eps = target.get("ebitda"), target.get("totalRevenue"), target.get("trailingEps")
    out = []
    # EV multiples are not meaningful for banks and insurers
    methods = ("P/E",) if target.get("sector") == "Financial Services" else ("P/E", "EV/EBITDA", "EV/Sales")
    for name in methods:
        values = pd.to_numeric(peers[name], errors="coerce")
        values = values[values > 0]
        if values.empty:
            continue
        m = float(values.median())
        implied = None
        if name == "P/E" and eps and eps > 0:
            implied = m * eps
        elif name == "EV/EBITDA" and ebitda and ebitda > 0 and shares:
            implied = (m * ebitda - net_debt) / shares
        elif name == "EV/Sales" and revenue and shares:
            implied = (m * revenue - net_debt) / shares
        if implied is not None:
            out.append({"Method": name, "Peer median": m, "Peers used": len(values), "Implied price": implied,
                        "vs. market": implied / price - 1 if price else None})
    return pd.DataFrame(out)
