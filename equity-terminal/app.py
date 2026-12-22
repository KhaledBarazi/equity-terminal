import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from streamlit_searchbox import st_searchbox

from terminal import analytics, data, fallback, forecasts, indicators, levels, search, style, summary, valuation

st.set_page_config(page_title="Equity Research Terminal", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")
st.markdown(style.CSS, unsafe_allow_html=True)
# long caches keep the number of Yahoo requests low; all visitors share them
company = st.cache_data(ttl=3600, show_spinner=False)(data.company)
history = st.cache_data(ttl=900, show_spinner=False)(data.history)
candles = st.cache_data(ttl=900, show_spinner=False)(data.candles)
statements = st.cache_data(ttl=86400, show_spinner=False)(data.statements)
news = st.cache_data(ttl=1800, show_spinner=False)(data.news)
analyst = st.cache_data(ttl=21600, show_spinner=False)(forecasts.fetch)
lookup = st.cache_data(ttl=86400, show_spinner=False)(search.remote)
ai_note = st.cache_data(ttl=86400, show_spinner=False)(summary.llm_note)

pct = lambda v: "n/a" if v is None or pd.isna(v) else f"{v:.1%}"
num = lambda v: "n/a" if v is None or pd.isna(v) else f"{v:,.2f}"
def big(v):
    if v is None or pd.isna(v):
        return "n/a"
    for size, s in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(v) >= size:
            return f"{v / size:,.2f}{s}"
    return f"{v:,.0f}"


def show(items):
    st.markdown(style.cards(items), unsafe_allow_html=True)


def polish(fig, height=420):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=10, t=30, b=10),
                      paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", colorway=style.COLORWAY, legend=dict(orientation="h"))
    fig.update_xaxes(gridcolor="#eef2f7")
    fig.update_yaxes(gridcolor="#eef2f7")
    return fig


# ---------- top bar ----------
top = st.columns([1.4, 4, 1], vertical_alignment="top")
top[0].markdown('<div class="brand">Equity<span>Terminal</span></div>', unsafe_allow_html=True)
with top[1]:
    picked = st_searchbox(lambda term: search.suggest(term, lookup), key="symbol",
                          placeholder="Search a company, ticker or crypto (try A, Shopify, BTC)", default="AAPL")
ticker = str(picked or "AAPL").strip().upper()
with top[2].popover("Settings", width="stretch"):
    period = st.selectbox("History for risk and backtest", ["1y", "2y", "5y", "10y"], index=2)
    bench_in = st.text_input("Benchmark (blank = automatic)", "").strip().upper()
    rf = st.number_input("Risk-free rate %", 0.0, 15.0, 4.3, 0.1) / 100
    peers_text = st.text_input("Peers for comps", "MSFT, GOOGL, META, AMZN")

try:
    with st.spinner(f"Loading {ticker}"):
        px = history(ticker, period)
except Exception as e:
    st.error(f"Could not load prices for {ticker}: {e}")
    st.stop()
try:
    info = company(ticker)
except Exception as e:
    info = {"longName": search.POPULAR.get(ticker, ticker)}
    derived = {}
    if "." not in ticker and "-" not in ticker:  # other listings may report in another currency
        try:
            derived = fallback.derive(float(px["Close"].iloc[-1]), statements(ticker))
        except Exception:
            pass
    if derived.get("marketCap"):
        info.update(derived)
        st.info("Yahoo's company summary is unavailable, so ratios are calculated from the latest annual statements "
                "(fiscal year, not trailing 12 months; assumes US dollar reporting). Forward P/E is not available.")
    else:
        st.warning(f"Company data is unavailable ({e}). Price charts still work; some numbers may show n/a.")

crypto = info.get("quoteType") == "CRYPTOCURRENCY" or ticker.endswith("-USD")
stock = not crypto and info.get("quoteType", "EQUITY") == "EQUITY"
bench = bench_in or ("BTC-USD" if crypto and ticker != "BTC-USD" else "SPY")
try:
    bench_px = history(bench, period)
    stats = analytics.risk_stats(px["Close"], bench_px["Close"], rf, days=365 if crypto and bench.endswith("-USD") else 252)
except Exception as e:
    stats = {}
    st.warning(f"Benchmark unavailable ({e}), so risk statistics are hidden.")

close = px["Close"]
price = info.get("currentPrice") or info.get("regularMarketPrice") or float(close.iloc[-1])
prev = info.get("previousClose") or (float(close.iloc[-2]) if len(close) > 1 else None)
year = px[px.index >= px.index[-1] - pd.DateOffset(years=1)]
st.markdown(style.hero(info, ticker, price, prev, float(year.Low.min()), float(year.High.max())), unsafe_allow_html=True)

links = ["Chart"] + (["Ratios", "Valuation", "Peers", "Forecasts"] if stock else []) + ["Risk", "Backtest", "News"]
st.markdown('<div class="nav">' + "".join(f'<a href="#{x.lower()}" target="_self">{x}</a>' for x in links) + "</div>",
            unsafe_allow_html=True)

beta = stats.get("Beta", info.get("beta"))
if crypto:
    show([("Market cap", info.get("marketCap"), big(info.get("marketCap"))), ("24h volume", info.get("volume24Hr"), big(info.get("volume24Hr"))),
          ("Circulating supply", info.get("circulatingSupply"), big(info.get("circulatingSupply"))), ("Beta", beta, num(beta))])
else:
    show([("Market cap", info.get("marketCap"), big(info.get("marketCap"))), ("P/E", info.get("trailingPE"), num(info.get("trailingPE"))),
          ("EV/EBITDA", info.get("enterpriseToEbitda"), num(info.get("enterpriseToEbitda"))), ("Beta", beta, num(beta))])


# ---------- chart (a fragment, so changing it does not reload the page) ----------
@st.fragment
def chart_section(ticker, crypto):
    st.subheader("Chart", anchor="chart")
    a, b = st.columns([3, 2], vertical_alignment="bottom")
    frames = {"1H": "1h", "4H": "4h", "8H": "8h", "12H": "12h", "Daily": "1d"}
    frame = a.segmented_control("Timeframe", list(frames), default="Daily", key="frame") or "Daily"
    with b.popover("Adjust levels", width="stretch"):
        bars = st.slider("Candles to analyse and show", 60, 750, 250, 10)
        c = st.columns(2)
        show_sr = c[0].toggle("Support / resistance", True)
        show_sd = c[1].toggle("Supply / demand", True)
        show_tl = c[0].toggle("Trendlines", True)
        show_sma = c[1].toggle("Moving averages", False)
        width = st.slider("Swing size (bigger = only major turns)", 2, 15, 5)
        per_side = st.slider("Zones on each side", 1, 6, 3)
        touches = st.slider("Minimum touches for support / resistance", 2, 6, 2)
        impulse = st.slider("Strength of move for supply / demand", 0.5, 4.0, 1.5, 0.25)
        mine = st.text_input("Your own price levels (comma separated)", key=f"mine{ticker}")
    try:
        full = candles(ticker, frames[frame], crypto)
    except Exception as e:
        st.warning(f"No {frame} data right now: {e}")
        return
    px = full.tail(bars)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.8, .2], vertical_spacing=.03)
    fig.add_trace(go.Candlestick(x=px.index, open=px.Open, high=px.High, low=px.Low, close=px.Close, name=ticker,
                                 increasing_line_color=style.UP, decreasing_line_color=style.DOWN), 1, 1)
    for n, color in ((50, style.ACCENT), (200, style.AMBER)) if show_sma else ():
        fig.add_trace(go.Scatter(x=px.index, y=full.Close.rolling(n).mean().tail(bars), name=f"SMA {n}", line=dict(color=color)), 1, 1)
    fig.add_trace(go.Bar(x=px.index, y=px.Volume, name="Volume", opacity=.4,
                         marker_color=[style.UP if c >= o else style.DOWN for o, c in zip(px.Open, px.Close)]), 2, 1)
    end, found = px.index[-1], []
    zones = levels.support_resistance(px, width, per_side, touches) if show_sr else []
    zones += levels.supply_demand(px, per_side, impulse) if show_sd else []
    colors = {"Support": style.UP, "Demand": style.BLUE, "Resistance": style.DOWN, "Supply": style.VIOLET}
    for z in zones:
        color = colors[z["kind"]]
        fig.add_shape(type="rect", x0=z.get("start", px.index[0]), x1=end, y0=z["low"], y1=z["high"], fillcolor=color,
                      opacity=.16, line=dict(color=color, width=1), editable=True, row=1, col=1)
        found.append({"Level": z["kind"], "From": z["low"], "To": z["high"]})
    labels, gap = [], (px.High.max() - px.Low.min()) * .03  # merge labels that would overlap
    for z in sorted(zones, key=lambda z: z["low"] + z["high"]):
        mid = (z["low"] + z["high"]) / 2
        if labels and mid - labels[-1][0] < gap:
            labels[-1][1][z["kind"]] = None
        else:
            labels.append((mid, {z["kind"]: None}))
    for mid, kinds in labels:
        fig.add_annotation(x=1, xref="paper", y=mid, yref="y", text=" · ".join(kinds), showarrow=False, xanchor="left",
                           font=dict(color="#475569", size=10))
    for t in levels.trendlines(px, width) if show_tl else []:
        fig.add_trace(go.Scatter(x=[t["x0"], t["x1"]], y=[t["y0"], t["y1"]], mode="lines", name=t["kind"],
                                 line=dict(color=style.UP if t["kind"] == "Uptrend" else style.DOWN, width=2, dash="dash")), 1, 1)
        found.append({"Level": f"{t['kind']} line (today)", "From": t["y1"], "To": t["y1"]})
    for text in mine.split(","):
        try:
            level = float(text.strip().replace("$", ""))
        except ValueError:
            continue
        fig.add_shape(type="line", x0=px.index[0], x1=end, y0=level, y1=level, line=dict(color=style.AMBER, width=2), editable=True, row=1, col=1)
        found.append({"Level": "Your level", "From": level, "To": level})
    polish(fig, 640)
    fig.update_layout(margin_r=110, xaxis_rangeslider_visible=False, dragmode="pan", newshape=dict(line=dict(color=style.ACCENT, width=2)))
    if not crypto:  # hide nights and weekends
        breaks = [dict(bounds=["sat", "mon"])]
        if frames[frame] != "1d" and not ("." in ticker and not ticker.endswith(".TO")):
            breaks.append(dict(bounds=[16, 9.5], pattern="hour"))
        fig.update_xaxes(rangebreaks=breaks)
    plot, side = st.columns([5, 1.25])
    side.markdown(
        style.signal(f"RSI · {frame}", indicators.read_rsi(indicators.rsi(full.Close).iloc[-1]),
                     "Relative Strength Index (14 candles). Above 70 is called overbought, below 30 oversold. A strong trend can stay there for a long time.")
        + style.signal(f"MACD · {frame}", indicators.read_macd(full.Close),
                       "Compares a 12 and 26 candle average. Bullish means the MACD line is above its 9 candle signal line. It reacts late."),
        unsafe_allow_html=True)
    side.caption("Describes recent price movement, not a buy or sell signal. In our 10-year daily test, these readings and the chart zones showed no reliable edge.")
    plot.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False, "scrollZoom": True,
                    "modeBarButtonsToAdd": ["drawline", "drawrect", "eraseshape"]})
    note = "Use the toolbar above the chart to draw your own lines and boxes; drag a shape to move it. Drawings reset when settings change. "
    if not crypto and frames[frame] in ("8h", "12h"):
        note += f"A stock session is shorter than 8 hours, so {frame} candles equal one trading day."
    elif crypto and frames[frame] != "1d":
        note += "Crypto candle times are UTC."
    st.caption(note)
    if found:
        with st.expander("Level prices"):
            st.dataframe(pd.DataFrame(found).style.format({"From": num, "To": num}), hide_index=True, width="stretch")


chart_section(ticker, crypto)


def forecast_section(a, ticker, price, info, px):
    t = a["targets"]
    if t:
        st.markdown("**12-month price targets**")
        show([("Lowest target", None, num(t.get("low"))), ("Average target", None, num(t.get("mean"))),
              ("Highest target", None, num(t.get("high"))),
              ("Upside to average", None, pct(t["mean"] / price - 1 if t.get("mean") else None))])
    r = a["ratings"]
    if r is not None:
        now = r.iloc[0]
        labels = {"strongBuy": "Strong buy", "buy": "Buy", "hold": "Hold", "sell": "Sell", "strongSell": "Strong sell"}
        fig = go.Figure(go.Bar(x=[now[k] for k in labels], y=list(labels.values()), orientation="h",
                               marker_color=[style.UP, "#5cc4a4", "#94a3b8", "#f08c8f", style.DOWN]))
        fig.update_yaxes(autorange="reversed")
        fig.update_layout(title="Number of analysts by rating")
        st.plotly_chart(polish(fig, 260), width="stretch", theme=None)

    st.markdown("**Earnings preview**")
    e, rev = a["eps"], a["revenue"]
    # estimates and the target history can be in another currency than a non-US listing (e.g. SHOP.TO)
    estimate_currency = e["currency"].iloc[0] if e is not None and "currency" in e else None
    mixed = (estimate_currency != info.get("currency", "USD")) if estimate_currency else "." in ticker
    if mixed:
        st.info(f"Analyst estimates are not in this listing's trading currency, so scenarios and the price target backtest are off.")
    if a["earnings"] is not None:
        upcoming = a["earnings"][a["earnings"]["Reported EPS"].isna()].index
        upcoming = [d for d in upcoming if d.date() >= pd.Timestamp.now(tz=d.tz).date()]
        if upcoming:
            st.markdown(f"Next report expected **{min(upcoming):%B %d, %Y}** (dates can change).")
    if e is not None and rev is not None:
        names = {"0q": "Current quarter", "+1q": "Next quarter", "0y": "Current year", "+1y": "Next year"}
        table = pd.DataFrame({"EPS low": e["low"], "EPS average": e["avg"], "EPS high": e["high"],
                              "Revenue average": rev["avg"], "Revenue growth": rev["growth"]}).rename(index=names)
        st.dataframe(table.style.format({"EPS low": num, "EPS average": num, "EPS high": num,
                                         "Revenue average": big, "Revenue growth": pct}), width="stretch")
        watch = [f"**Revenue** against the {big(rev.loc['0q', 'avg'])} consensus for the current quarter.",
                 f"**Earnings per share** against {num(e.loc['0q', 'avg'])}. Check whether a beat comes from sales or one-off items."]
        if info.get("grossMargins"):
            watch.append(f"**Gross margin** against {pct(info['grossMargins'])}: a drop can outweigh a sales beat.")
        watch.append("**Guidance:** management's outlook often moves the price more than the quarter itself.")
        st.markdown("What to watch:\n" + "\n".join(f"- {w}" for w in watch))
    table = forecasts.scenarios(price, e.loc["+1y"]) if not mixed and e is not None and "+1y" in e.index else None
    if table is not None:
        st.markdown("**Bull, base and bear scenarios** (next fiscal year)")
        st.dataframe(table.style.format({"Earnings per share": num, "P/E used": num, "Implied price": num, "vs. today": pct}),
                     hide_index=True, width="stretch")
        st.caption("Uses the lowest, average and highest analyst earnings, with today's multiple moved down or up 15%. "
                   "The 15% is our assumption. These are illustrations, not probabilities.")

    st.markdown("**Backtest: how accurate were they?**")
    if a["earnings"] is not None and a["prices"] is not None:
        rec = forecasts.earnings_record(a["earnings"], a["prices"])
        if len(rec):
            beats = rec[rec.Beat]
            st.markdown(f"Earnings beat the estimate in **{len(beats)} of {len(rec)}** reports. "
                        f"The stock still **fell after {(beats['Price move'] < 0).sum()} of those beats**. "
                        f"Typical move on results: **±{rec['Price move'].abs().median():.1%}**.")
            with st.expander("Every report"):
                st.dataframe(rec.style.format({"Estimate": num, "Actual": num, "Price move": pct}), hide_index=True, width="stretch")
    if not mixed and a["history"] is not None and a["prices"] is not None:
        rec = forecasts.target_record(a["history"], a["prices"], a["splits"])
        if len(rec) >= 20:
            st.markdown(f"Across **{len(rec):,}** price targets issued at least a year before the latest price:")
            show([("Right direction", None, pct(rec.direction.mean())), ("Always guessing up", None, pct(rec.rose.mean())),
                  ("Target touched within a year", None, pct(rec.reached.mean())),
                  ("Typical miss after a year", None, pct(rec.error.median())), ("Miss if you assumed no change", None, pct(rec.naive.median()))])
            st.caption("Compare analysts with the simple guesses: they help only if their direction beats 'always up' and their miss beats 'no change'. "
                       "Targets overlap in time, cover one stock and come from Yahoo's records, so this is a rough check.")
        else:
            st.caption("Too few year-old price targets to judge accuracy.")


# ---------- company sections ----------
if stock:
    st.subheader("Ratios", anchor="ratios")
    st.caption("Hover (or tap) any card to see what it means.")
    groups = {
        "Valuation": [("Forward P/E", num, "forwardPE"), ("Price/Book", num, "priceToBook"), ("EV/Sales", num, "enterpriseToRevenue")],
        "Profitability": [("Gross margin", pct, "grossMargins"), ("Operating margin", pct, "operatingMargins"), ("Net margin", pct, "profitMargins"), ("ROE", pct, "returnOnEquity"), ("ROA", pct, "returnOnAssets")],
        "Health and growth": [("Current ratio", num, "currentRatio"), ("Quick ratio", num, "quickRatio"), ("Debt/Equity", num, "debtToEquity"), ("Revenue growth", pct, "revenueGrowth"), ("Earnings growth", pct, "earningsGrowth")],
    }
    for title, rows in groups.items():
        st.markdown(f"**{title}**")
        show([(label, info.get(key), f(info.get(key))) for label, f, key in rows])

    st.subheader("Valuation", anchor="valuation")
    st.caption("A discounted cash flow (DCF) values a company by the cash it may produce in future, expressed in today's money.")
    try:
        stm = statements(ticker)
        fcf = data.fcf_history(stm)
    except Exception as e:
        stm, fcf = None, None
        st.warning(f"Statements unavailable: {e}")
    shares = info.get("impliedSharesOutstanding") or info.get("sharesOutstanding")
    if info.get("sector") == "Financial Services":
        st.info("A free-cash-flow DCF is not meaningful for banks and insurers. Use the peer comparison instead.")
    elif info.get("financialCurrency") and info.get("currency") and info["financialCurrency"] != info["currency"]:
        st.info(f"Statements are in {info['financialCurrency']} but the stock trades in {info['currency']}. DCF is off to avoid mixing currencies.")
    elif fcf is None or not shares or fcf.iloc[0] <= 0:
        st.info("DCF needs positive free cash flow and a share count. This company does not have both.")
    else:
        debt, cash = info.get("totalDebt") or 0, info.get("totalCash") or 0
        base_wacc = valuation.wacc(info.get("beta") or stats.get("Beta") or 1.0, info.get("marketCap") or price * shares, debt, rf=rf)
        rev = data.revenue_history(stm)
        hist_g = (rev.iloc[0] / rev.iloc[-1]) ** (1 / (len(rev) - 1)) - 1 if rev is not None and len(rev) > 1 and rev.iloc[-1] > 0 else .05
        c = st.columns(3)
        g = c[0].slider("Year-1 cash flow growth %", -20.0, 50.0, float(round(min(max(hist_g, -.2), .3) * 100, 1)), 0.5, key=f"g{ticker}",
                        help="How fast free cash flow grows next year. It fades to the terminal rate by year 5.") / 100
        r = c[1].slider("Discount rate (WACC) %", 4.0, 25.0, float(round(min(max(base_wacc, .06), .25) * 100, 1)), 0.1, key=f"r{ticker}",
                        help="The yearly return investors require. Higher makes future cash worth less today.") / 100
        tg = c[2].slider("Terminal growth %", 0.0, 4.0, 2.5, 0.1, key=f"t{ticker}", help="Long-run growth after year 5.") / 100
        args = (float(fcf.iloc[0]), g, r, tg, debt - cash, shares)
        try:
            res = valuation.dcf(*args)
            implied = valuation.reverse_dcf(price, args[0], r, tg, debt - cash, shares)
            show([("Value per share", res["per_share"], num(res["per_share"])), ("Market-implied growth", implied, pct(implied)),
                  ("Terminal value share", res["terminal_share"], pct(res["terminal_share"])), ("Base FCF", args[0], big(args[0]))])
            gap = res["per_share"] / price - 1
            st.markdown(f"Under these assumptions the model value is **{abs(gap):.0%} {'above' if gap >= 0 else 'below'}** the market price.")
            with st.expander("Sensitivity table: how the value changes with the assumptions"):
                st.caption("Rows are discount rates, columns are terminal growth rates.")
                st.dataframe(valuation.sensitivity(*args).style.format("{:,.2f}"), width="stretch")
            with st.expander("Monte Carlo: thousands of runs with varied assumptions"):
                sims = valuation.monte_carlo(*args)
                q = pd.Series(sims).quantile([.05, .5, .95])
                st.caption(f"90% of {len(sims):,} runs fall between {num(q[.05])} and {num(q[.95])}; the middle is {num(q[.5])}. This is model output, not a probability of gain.")
                fig = go.Figure(go.Histogram(x=sims, nbinsx=60))
                fig.add_vline(x=price, line_color="#0f172a", line_dash="dash", annotation_text="Market")
                st.plotly_chart(polish(fig, 300), width="stretch", theme=None)
        except ValueError as e:
            st.warning(str(e))

    st.subheader("Peers", anchor="peers")
    st.caption("Comparable companies analysis: what would this share be worth at the typical multiple of similar firms? Edit the list in Settings.")
    if st.toggle("Load peer data", False, help="Off by default to save data requests"):
        rows, failed, other = [], [], []
        for p in dict.fromkeys(x.strip().upper() for x in peers_text.split(",") if x.strip()):
            if p == ticker:
                continue
            try:
                peer = company(p)
                rows.append(valuation.comps_row(p, peer))
                if peer.get("sector") != info.get("sector"):
                    other.append(p)
            except Exception:
                failed.append(p)
        if failed:
            st.warning("Could not load: " + ", ".join(failed))
        if other:
            st.warning(f"Different sector from {ticker}: {', '.join(other)}. Change the peers before relying on implied prices.")
        if rows:
            peers = pd.DataFrame(rows)
            table = pd.concat([pd.DataFrame([valuation.comps_row(ticker, info)]), peers], ignore_index=True)
            st.dataframe(table.style.format({"Market cap": big, "P/E": num, "Fwd P/E": num, "EV/EBITDA": num,
                                             "EV/Sales": num, "Op. margin": pct, "Rev. growth": pct}), hide_index=True, width="stretch")
            implied = valuation.implied_prices({**info, "currentPrice": price}, peers)
            if info.get("financialCurrency") != info.get("currency"):
                st.info("Implied prices hidden: statement and trading currencies differ.")
            elif not implied.empty:
                st.markdown("**Implied share price** (this company is left out of the medians)")
                st.dataframe(implied.style.format({"Peer median": num, "Implied price": num, "vs. market": pct}), hide_index=True, width="stretch")
            st.download_button("Download comps CSV", table.to_csv(index=False), f"{ticker}_comps.csv")


    st.subheader("Forecasts", anchor="forecasts")
    st.caption("What Wall Street analysts expect, an earnings preview, and how accurate past forecasts were.")
    if st.toggle("Load analyst forecasts", False, help="Off by default to save data requests"):
        try:
            with st.spinner("Loading analyst data"):
                a = analyst(ticker)
        except Exception as e:
            a = None
            st.warning(f"Analyst data is unavailable right now ({e}). Try again later.")
        if a:
            forecast_section(a, ticker, price, info, px)


# ---------- risk, backtest, news ----------
st.subheader("Risk", anchor="risk")
if stats:
    st.caption(f"Measured on daily prices over {period}, against {bench}. Hover any card for its meaning.")
    show([(k, v, num(v) if k in ("Sharpe", "Sortino", "Beta") else pct(v)) for k, v in stats.items()])
    dd = analytics.drawdown(close)
    fig = go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", name="Drawdown", line=dict(color=style.DOWN)))
    fig.update_yaxes(tickformat=".0%")
    fig.update_layout(title="How far below its previous peak")
    st.plotly_chart(polish(fig, 280), width="stretch", theme=None)

st.subheader("Backtest", anchor="backtest")
st.caption("Tests a simple rule on past data: hold while the short moving average is above the long one, otherwise sit in cash.")
c = st.columns(3)
fast = c[0].number_input("Short average (days)", 5, 100, 20)
slow = c[1].number_input("Long average (days)", 20, 300, 100)
cost = c[2].number_input("Cost per trade (basis points)", 0, 100, 5, help="100 basis points = 1%")
try:
    eq = analytics.backtest(close, int(fast), int(slow), cost)
    final = eq.iloc[-1] - 1
    st.markdown(f"The rule returned **{final['Strategy']:+.0%}**; simply holding returned **{final['Buy & hold']:+.0%}**.")
    fig = go.Figure([go.Scatter(x=eq.index, y=eq[n], name=n) for n in eq])
    st.plotly_chart(polish(fig, 340), width="stretch", theme=None)
    st.caption("Signals trade the next day. One asset and hand-picked settings: this is not evidence of an edge.")
except ValueError as e:
    st.info(str(e))

st.subheader("News", anchor="news")
try:
    items = news(ticker)
except Exception:
    items = []
    st.warning("News is unavailable right now.")
bull, bear = summary.rule_note(info, stats)
name = info.get("longName") or info.get("shortName") or ticker
st.markdown(summary.paragraph(name, price, price / prev - 1 if prev else None, stats, bull, bear))
st.caption("Written automatically from fixed thresholds that are not adjusted for industry.")
try:
    os.environ.setdefault("ANTHROPIC_API_KEY", st.secrets["ANTHROPIC_API_KEY"])
except Exception:
    pass  # no key configured: the AI button stays hidden
if os.getenv("ANTHROPIC_API_KEY") and st.button("Write AI analyst note"):
    try:
        facts = {k: info.get(k) for k in ("longName", "sector", "marketCap", "trailingPE", "forwardPE", "revenueGrowth", "operatingMargins", "debtToEquity")}
        st.markdown(ai_note(ticker, {**facts, **{k: round(float(v), 3) for k, v in stats.items()}}, items[:8]))
    except Exception as e:
        st.error(f"AI note failed: {e}")
for n in items:
    st.markdown(style.news_card(n, summary.headline_tone(n["title"])), unsafe_allow_html=True)
st.divider()
st.caption("Data: Yahoo Finance, may be delayed or wrong. For education, not investment advice.")
