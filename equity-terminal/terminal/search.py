"""Type-ahead suggestions for stocks, ETFs and crypto."""
import yfinance as yf

POPULAR = dict(x.split(":") for x in (
    "AAPL:Apple|MSFT:Microsoft|NVDA:NVIDIA|AMZN:Amazon|GOOGL:Alphabet|META:Meta|TSLA:Tesla|AMD:AMD|AVGO:Broadcom|NFLX:Netflix|"
    "JPM:JPMorgan Chase|BAC:Bank of America|V:Visa|MA:Mastercard|WMT:Walmart|COST:Costco|XOM:Exxon Mobil|JNJ:Johnson & Johnson|"
    "LLY:Eli Lilly|UNH:UnitedHealth|DIS:Disney|KO:Coca-Cola|PLTR:Palantir|COIN:Coinbase|ADBE:Adobe|CRM:Salesforce|ORCL:Oracle|"
    "SHOP.TO:Shopify (TSX)|RY.TO:Royal Bank of Canada|TD.TO:TD Bank|ENB.TO:Enbridge|CNR.TO:CN Railway|"
    "SPY:S&P 500 ETF|QQQ:Nasdaq 100 ETF|BTC-USD:Bitcoin|ETH-USD:Ethereum|SOL-USD:Solana|XRP-USD:XRP|DOGE-USD:Dogecoin|"
    "ADA-USD:Cardano|BNB-USD:BNB|LTC-USD:Litecoin|AVAX-USD:Avalanche|LINK-USD:Chainlink").split("|"))


def local(term):
    t = term.strip().upper()
    starts = [s for s, n in POPULAR.items() if s.startswith(t) or n.upper().startswith(t)]
    return [(f"{s}  ·  {POPULAR[s]}", s) for s in starts]


def remote(term):
    kinds = {"EQUITY", "ETF", "CRYPTOCURRENCY", "INDEX"}
    quotes = yf.Search(term, max_results=8, news_count=0).quotes
    return [(f"{q['symbol']}  ·  {q.get('shortname') or q.get('longname') or ''}", q["symbol"])
            for q in quotes if q.get("symbol") and q.get("quoteType") in kinds]


def suggest(term, lookup=remote):
    term = term.strip()
    if not term:
        return []
    out = local(term)
    if len(term) >= 2:
        try:
            out += lookup(term)
        except Exception:  # search is a convenience; the built-in list still works
            pass
    seen = {}
    for label, sym in out:
        seen.setdefault(sym, label)
    typed = term.upper()
    if typed not in seen and " " not in typed:
        seen[typed] = f"{typed}  ·  use this symbol"
    return [(label, sym) for sym, label in seen.items()][:10]
