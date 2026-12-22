"""Rebuild key ratios from the financial statements when Yahoo withholds its company summary."""
from terminal import data


def derive(price, stm):
    """Figures are for the latest fiscal year (not trailing 12 months). Assumes statements and price share a currency."""
    inc, bal, cash = stm["income"], stm["balance"], stm["cash"]

    def get(frame, *names, ago=0):
        s = data._row(frame, *names)
        return float(s.iloc[ago]) if s is not None and len(s) > ago else None

    def div(a, b):
        return a / b if a is not None and b is not None and b > 0 else None

    def growth(*names):
        now, before = get(inc, *names), get(inc, *names, ago=1)
        return now / before - 1 if now is not None and before and before > 0 else None

    revenue, profit = get(inc, "Total Revenue", "Operating Revenue"), get(inc, "Net Income", "Net Income Common Stockholders")
    ebitda, eps = get(inc, "EBITDA", "Normalized EBITDA"), get(inc, "Diluted EPS", "Basic EPS")
    shares = get(bal, "Ordinary Shares Number", "Share Issued") or get(inc, "Diluted Average Shares")
    equity, assets = get(bal, "Stockholders Equity", "Common Stock Equity"), get(bal, "Total Assets")
    debt = get(bal, "Total Debt")
    money = get(bal, "Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents")
    current, owed = get(bal, "Current Assets"), get(bal, "Current Liabilities")
    mcap = price * shares if shares else None
    ev = mcap + (debt or 0) - (money or 0) if mcap else None
    return {
        "marketCap": mcap, "sharesOutstanding": shares, "totalDebt": debt, "totalCash": money,
        "totalRevenue": revenue, "ebitda": ebitda, "trailingEps": eps,
        "trailingPE": div(price, eps), "priceToBook": div(mcap, equity),
        "enterpriseToRevenue": div(ev, revenue), "enterpriseToEbitda": div(ev, ebitda),
        "grossMargins": div(get(inc, "Gross Profit"), revenue), "operatingMargins": div(get(inc, "Operating Income"), revenue),
        "profitMargins": div(profit, revenue), "returnOnEquity": div(profit, equity), "returnOnAssets": div(profit, assets),
        "currentRatio": div(current, owed),
        "quickRatio": div(current - (get(bal, "Inventory") or 0), owed) if current is not None else None,
        "debtToEquity": div(debt * 100, equity) if debt is not None else None,
        "revenueGrowth": growth("Total Revenue", "Operating Revenue"), "earningsGrowth": growth("Net Income"),
        # banks and insurers do not split current from long-term assets
        "sector": "Financial Services" if current is None and assets else None,
    }
