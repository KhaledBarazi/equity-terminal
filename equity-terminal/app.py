import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from terminal import analytics, data, levels, style, summary, valuation

st.set_page_config(page_title="Equity Research Terminal", layout="wide")
st.markdown(style.CSS, unsafe_allow_html=True)
# long caches keep the number of Yahoo requests low; all visitors share them
company = st.cache_data(ttl=3600, show_spinner=False)(data.company)
history = st.cache_data(ttl=900, show_spinner=False)(data.history)
statements = st.cache_data(ttl=86400, show_spinner=False)(data.statements)
news = st.cache_data(ttl=1800, show_spinner=False)(data.news)

pct = lambda v: "n/a" if v is None or pd.isna(v) else f"{v:.1%}"
num = lambda v: "n/a" if v is None or pd.isna(v) else f"{v:,.2f}"
def big(v):
    if v is None or pd.isna(v):
        return "n/a"
    for size, s in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(v) >= size:
            return f"{v / size:,.2f}{s}"
    return f"{v:,.0f}"


def chart(fig, height=420):
    fig.update_layout(template="plotly_dark", height=height, margin=dict(l=10, r=10, t=30, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=style.COLORWAY,
                      legend=dict(orientation="h"), hovermode="x unified")
    fig.update_xaxes(gridcolor="#1b2638")
    fig.update_yaxes(gridcolor="#1b2638")
    st.plotly_chart(fig, width="stretch")


with st.sidebar:
    st.markdown('<div class="brand">EQUITY<span>TERMINAL</span></div>', unsafe_allow_html=True)
    with st.form("go"):
        ticker = st.text_input("Ticker", "AAPL", help="Canadian listings end in .TO").strip().upper()
        peers_text = st.text_input("Peers (comma separated)", "MSFT, GOOGL, META, AMZN")
        period = st.selectbox("History", ["1y", "2y", "5y", "10y"], index=2)
        bench = st.text_input("Benchmark", "SPY").strip().upper()
        st.form_submit_button("Research", type="primary", width="stretch")
    rf = st.number_input("Risk-free rate %", 0.0, 15.0, 4.3, 0.1) / 100
    st.caption("Source: Yahoo Finance, may be delayed. For education, not investment advice.")

try:
    with st.spinner(f"Loading {ticker}"):
        px = history(ticker, period)
except Exception as e:
    st.error(f"Could not load prices for {ticker}: {e}")
    st.stop()
try:
    info = company(ticker)
except Exception as e:
    info = {"longName": ticker}
    st.warning(f"Company data is unavailable ({e}). Price charts still work; ratios and valuations may show n/a.")
try:
    bench_px = history(bench, period)
except Exception as e:
    bench_px = None
    st.warning(f"Benchmark unavailable ({e}), so risk statistics are hidden.")

close = px["Close"]
price = info.get("currentPrice") or float(close.iloc[-1])
prev = info.get("previousClose") or (float(close.iloc[-2]) if len(close) > 1 else None)
stats = analytics.risk_stats(close, bench_px["Close"], rf) if bench_px is not None else {}

year = px[px.index >= px.index[-1] - pd.DateOffset(years=1)]
st.markdown(style.hero(info, ticker, price, prev, float(year.Low.min()), float(year.High.max())), unsafe_allow_html=True)
if info.get("financialCurrency") and info.get("financialCurrency") != info.get("currency"):
    st.caption(f"Reports in {info['financialCurrency']}, trades in {info.get('currency')}: EV multiples and DCF are hidden to avoid mixing currencies.")
m = st.columns(4)
m[0].metric("Market cap", big(info.get("marketCap")))
m[1].metric("P/E", num(info.get("trailingPE")))
m[2].metric("EV/EBITDA", num(info.get("enterpriseToEbitda")))
m[3].metric("Beta", num(info.get("beta")))

tabs = st.tabs(["Chart", "Ratios", "DCF", "Comps", "Risk", "Backtest", "News & note"])

with tabs[0]:
    c = st.columns([1.3, 1, 1, 1, 1])
    lookback = c[0].selectbox("Detect levels over", ["6 months", "1 year", "2 years"], index=1)
    show_sr = c[1].toggle("Support / resistance", True)
    show_sd = c[2].toggle("Supply / demand", True)
    show_tl = c[3].toggle("Trendlines", True)
    show_sma = c[4].toggle("Moving averages", False)
    recent = px.tail({"6 months": 126, "1 year": 252, "2 years": 504}[lookback])
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.75, .25], vertical_spacing=.03)
    fig.add_trace(go.Candlestick(x=px.index, open=px.Open, high=px.High, low=px.Low, close=close, name=ticker,
                                 increasing_line_color=style.UP, decreasing_line_color=style.DOWN), 1, 1)
    for n in (50, 200) if show_sma else ():
        fig.add_trace(go.Scatter(x=px.index, y=close.rolling(n).mean(), name=f"SMA {n}"), 1, 1)
    fig.add_trace(go.Bar(x=px.index, y=px.Volume, name="Volume", marker_color=[style.UP if c >= o else style.DOWN for o, c in zip(px.Open, close)], opacity=.45), 2, 1)
    found = []
    end = px.index[-1]
    zones = levels.support_resistance(recent) if show_sr else []
    zones += levels.supply_demand(recent) if show_sd else []
    for z in zones:
        color = {"Support": style.UP, "Demand": style.BLUE, "Resistance": style.DOWN, "Supply": style.VIOLET}[z["kind"]]
        start = z.get("start", recent.index[0])
        fig.add_shape(type="rect", x0=start, x1=end, y0=z["low"], y1=z["high"], fillcolor=color, opacity=.18,
                      line=dict(color=color, width=1), row=1, col=1)
        found.append({"Level": z["kind"], "From": z["low"], "To": z["high"], "Touches": z.get("touches")})
    # merge labels that would print on top of each other
    gap, labels = (recent.High.max() - recent.Low.min()) * .03, []
    for z in sorted(zones, key=lambda z: z["low"] + z["high"]):
        mid = (z["low"] + z["high"]) / 2
        if labels and mid - labels[-1][0] < gap:
            if z["kind"] not in labels[-1][1]:
                labels[-1][1].append(z["kind"])
        else:
            labels.append((mid, [z["kind"]]))
    for mid, kinds in labels:
        fig.add_annotation(x=end, y=mid, text=" · ".join(kinds), showarrow=False, xanchor="left",
                           font=dict(color="#c5d0e0", size=11), row=1, col=1)
    for t in levels.trendlines(recent) if show_tl else []:
        color = style.UP if t["kind"] == "Uptrend" else style.DOWN
        fig.add_trace(go.Scatter(x=[t["x0"], t["x1"]], y=[t["y0"], t["y1"]], mode="lines", name=t["kind"],
                                 line=dict(color=color, width=2, dash="dash")), 1, 1)
        found.append({"Level": f"{t['kind']} line (today)", "From": t["y1"], "To": t["y1"], "Touches": t["touches"]})
    fig.update_layout(xaxis_rangeslider_visible=False, hovermode="closest")
    # open on the detection window; double-click the chart to see all history
    pad = (recent.High.max() - recent.Low.min()) * .05
    fig.update_xaxes(range=[recent.index[0], end + pd.Timedelta(days=len(recent) // 4)])
    fig.update_yaxes(range=[recent.Low.min() - pad, recent.High.max() + pad], row=1, col=1)
    chart(fig, 620)
    if found:
        table = pd.DataFrame(found)
        table["Touches"] = table["Touches"].map(lambda v: "-" if pd.isna(v) else str(int(v)))
        st.dataframe(table.style.format({"From": num, "To": num}),
                     hide_index=True, width="stretch")
    st.caption("Levels are found by fixed rules from past prices. They are not forecasts; a line or zone is shown only when one qualifies.")

with tabs[1]:
    groups = {
        "Valuation": [("P/E", num, "trailingPE"), ("Forward P/E", num, "forwardPE"), ("Price/Book", num, "priceToBook"), ("EV/Sales", num, "enterpriseToRevenue")],
        "Profitability": [("Gross margin", pct, "grossMargins"), ("Operating margin", pct, "operatingMargins"), ("Net margin", pct, "profitMargins"), ("ROE", pct, "returnOnEquity"), ("ROA", pct, "returnOnAssets")],
        "Health & growth": [("Current ratio", num, "currentRatio"), ("Quick ratio", num, "quickRatio"), ("Debt/Equity %", num, "debtToEquity"), ("Revenue growth", pct, "revenueGrowth"), ("Earnings growth", pct, "earningsGrowth")],
    }
    for col, (title, rows) in zip(st.columns(3), groups.items()):
        col.subheader(title)
        col.table(pd.DataFrame({"Value": [f(info.get(k)) for _, f, k in rows]}, index=[r[0] for r in rows]))

with tabs[2]:
    try:
        stm = statements(ticker)
        fcf = data.fcf_history(stm)
    except Exception as e:
        stm, fcf = None, None
        st.warning(f"Statements unavailable: {e}")
    shares = info.get("impliedSharesOutstanding") or info.get("sharesOutstanding")
    if info.get("sector") == "Financial Services":
        st.info("A free-cash-flow DCF is not meaningful for banks and insurers. Use Comps (P/E) instead.")
    elif info.get("financialCurrency") and info.get("currency") and info["financialCurrency"] != info["currency"]:
        st.info(f"Statements are in {info['financialCurrency']} but the stock trades in {info['currency']}. DCF is disabled to avoid mixing currencies.")
    elif fcf is None or not shares or fcf.iloc[0] <= 0:
        st.info("DCF needs positive free cash flow and a share count. This company does not have both.")
    else:
        debt, cash = info.get("totalDebt") or 0, info.get("totalCash") or 0
        base_wacc = valuation.wacc(info.get("beta") or 1.0, info.get("marketCap") or price * shares, debt, rf=rf)
        rev = data.revenue_history(stm)
        hist_g = (rev.iloc[0] / rev.iloc[-1]) ** (1 / (len(rev) - 1)) - 1 if rev is not None and len(rev) > 1 and rev.iloc[-1] > 0 else .05
        c = st.columns(3)
        # keyed by ticker so assumptions reset for each company
        g = c[0].slider("Year-1 FCF growth %", -20.0, 50.0, float(round(min(max(hist_g, -.2), .3) * 100, 1)), 0.5, key=f"g{ticker}") / 100
        r = c[1].slider("Discount rate (WACC) %", 4.0, 25.0, float(round(min(max(base_wacc, .06), .25) * 100, 1)), 0.1, key=f"r{ticker}") / 100
        tg = c[2].slider("Terminal growth %", 0.0, 4.0, 2.5, 0.1, key=f"t{ticker}") / 100
        args = (float(fcf.iloc[0]), g, r, tg, debt - cash, shares)
        try:
            res = valuation.dcf(*args)
            k = st.columns(4)
            k[0].metric("Value per share", num(res["per_share"]), f"{res['per_share'] / price - 1:+.1%} vs. market")
            implied = valuation.reverse_dcf(price, args[0], r, tg, debt - cash, shares)
            k[1].metric("Market-implied growth", pct(implied), help="Reverse DCF: year-1 growth that justifies today's price")
            k[2].metric("Terminal value share", pct(res["terminal_share"]))
            k[3].metric("Base FCF", big(args[0]))
            st.subheader("Sensitivity: WACC (rows) × terminal growth (columns)")
            st.dataframe(valuation.sensitivity(*args).style.format("{:,.2f}"), width="stretch")
            sims = valuation.monte_carlo(*args)
            st.subheader("Monte Carlo")
            st.caption(f"{len(sims):,} runs. P5 {num(pd.Series(sims).quantile(.05))} · median {num(pd.Series(sims).median())} · "
                       f"P95 {num(pd.Series(sims).quantile(.95))} · {(sims > price).mean():.0%} of runs above market price (model output, not a probability of gain)")
            fig = go.Figure(go.Histogram(x=sims, nbinsx=60))
            fig.add_vline(x=price, line_color="#ffffff", line_dash="dash", annotation_text="Market")
            chart(fig, 320)
        except ValueError as e:
            st.warning(str(e))

with tabs[3]:
    rows, failed, other = [], [], []
    load = st.toggle("Load peer data", False, help="Off by default to save data requests")
    for p in dict.fromkeys(x.strip().upper() for x in peers_text.split(",") if load and x.strip()):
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
        st.warning(f"Different sector from {ticker}: {', '.join(other)}. Change the peers in the sidebar before relying on implied prices.")
    if not rows:
        st.info("Add peer tickers in the sidebar and switch on Load peer data.")
    else:
        peers = pd.DataFrame(rows)
        table = pd.concat([pd.DataFrame([valuation.comps_row(ticker, info)]), peers], ignore_index=True)
        st.dataframe(table.style.format({"Market cap": big, "P/E": num, "Fwd P/E": num, "EV/EBITDA": num,
                                         "EV/Sales": num, "Op. margin": pct, "Rev. growth": pct}), hide_index=True, width="stretch")
        implied = valuation.implied_prices({**info, "currentPrice": price}, peers)
        if info.get("financialCurrency") != info.get("currency"):
            st.info("Implied prices hidden: statement and trading currencies differ.")
        elif not implied.empty:
            st.subheader("Implied share price (target excluded from medians)")
            st.dataframe(implied.style.format({"Peer median": num, "Implied price": num, "vs. market": pct}), hide_index=True, width="stretch")
        st.download_button("Download comps CSV", table.to_csv(index=False), f"{ticker}_comps.csv")

with tabs[4]:
    cols = st.columns(3)
    for i, (k, v) in enumerate(stats.items()):
        cols[i % 3].metric(k, num(v) if k in ("Sharpe", "Sortino", "Beta") else pct(v))
    dd = analytics.drawdown(close)
    fig = go.Figure(go.Scatter(x=dd.index, y=dd, fill="tozeroy", name="Drawdown"))
    fig.update_yaxes(tickformat=".0%")
    chart(fig, 300)

with tabs[5]:
    c = st.columns(3)
    fast = c[0].number_input("Fast SMA", 5, 100, 20)
    slow = c[1].number_input("Slow SMA", 20, 300, 100)
    cost = c[2].number_input("Cost per trade (bps)", 0, 100, 5)
    try:
        eq = analytics.backtest(close, int(fast), int(slow), cost)
        fig = go.Figure([go.Scatter(x=eq.index, y=eq[n], name=n) for n in eq])
        chart(fig)
        st.caption("Growth of 1 unit. Signals trade the next day; idle cash earns nothing. One stock and hand-picked windows: this is not evidence of an edge.")
    except ValueError as e:
        st.info(str(e))

with tabs[6]:
    try:
        items = news(ticker)
    except Exception:
        items = []
        st.warning("News is unavailable right now.")
    bull, bear = summary.rule_note(info, stats)
    a, b = st.columns(2)
    a.subheader("Strengths")
    a.markdown("\n".join(f"- {x}" for x in bull) or "None triggered by the screening rules.")
    b.subheader("Concerns")
    b.markdown("\n".join(f"- {x}" for x in bear) or "None triggered by the screening rules.")
    st.caption("Generated from fixed thresholds that are not adjusted for industry.")
    if st.button("Write AI analyst note", help="Needs ANTHROPIC_API_KEY"):
        try:
            facts = {k: info.get(k) for k in ("longName", "sector", "marketCap", "trailingPE", "forwardPE", "revenueGrowth", "operatingMargins", "debtToEquity")}
            note = summary.llm_note(ticker, {**facts, **stats}, items)
            st.write(note) if note else st.info("Set the ANTHROPIC_API_KEY environment variable to enable this.")
        except Exception as e:
            st.error(f"AI note failed: {e}")
    st.subheader("Headlines")
    for n in items:
        st.markdown(style.news_card(n, summary.headline_tone(n["title"])), unsafe_allow_html=True)
