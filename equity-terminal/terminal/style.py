"""Look and feel: CSS, the company header and the shared chart theme."""
from html import escape

UP, DOWN, ACCENT, BLUE, VIOLET, MUTED = "#2dd4a7", "#ff6b7a", "#f5b942", "#5aa9ff", "#a78bfa", "#8593a8"
COLORWAY = [ACCENT, BLUE, VIOLET, UP, DOWN]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap');
html, body, .stApp, button, input { font-family: 'Inter', system-ui, sans-serif; }
.stApp { background: radial-gradient(1100px 500px at 75% -10%, #16233b 0%, #0a0f18 60%); }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.5rem; max-width: 1400px; }
section[data-testid="stSidebar"] { background: #0d1420; border-right: 1px solid #1e2a3d; }
.brand { font: 700 1.15rem 'JetBrains Mono', monospace; letter-spacing: .06em; margin-bottom: .8rem; }
.brand span { color: #f5b942; }
[data-testid="stMetric"] { background: linear-gradient(160deg,#141e2f,#101826); border: 1px solid #223049;
  border-radius: 12px; padding: 14px 16px; transition: border-color .15s; }
[data-testid="stMetric"]:hover { border-color: #f5b94288; }
[data-testid="stMetricLabel"] { color: #8593a8; text-transform: uppercase; letter-spacing: .07em; }
[data-testid="stMetricValue"] { font-family: 'JetBrains Mono', monospace; font-size: 1.6rem; }
.stTabs [data-baseweb="tab-list"], .stTabs [role="tablist"] { gap: 4px; }
.stTabs [role="tab"] { padding: 4px 16px; border-radius: 8px 8px 0 0; }
.stTabs [role="tab"][aria-selected="true"] { background: #f5b9421a; }
.hero { display: flex; flex-wrap: wrap; gap: 24px; justify-content: space-between; align-items: center;
  background: linear-gradient(120deg,#152139,#101826 70%); border: 1px solid #223049; border-left: 4px solid #f5b942;
  border-radius: 14px; padding: 22px 26px; margin-bottom: 14px; }
.hero h1 { font-size: 1.8rem; margin: 6px 0; padding: 0; }
.chip { display: inline-block; border: 1px solid #2c3c59; border-radius: 99px; padding: 2px 10px; margin-right: 6px;
  font-size: .75rem; color: #aab6c9; }
.chip.tick { background: #f5b942; border-color: #f5b942; color: #0a0f18; font-weight: 700; }
.price { font: 700 2.5rem 'JetBrains Mono', monospace; text-align: right; }
.move { font: 500 1rem 'JetBrains Mono', monospace; text-align: right; }
.range { min-width: 230px; font-size: .75rem; color: #8593a8; }
.bar { position: relative; height: 6px; border-radius: 9px; margin: 8px 0; background: linear-gradient(90deg,#ff6b7a,#f5b942,#2dd4a7); }
.dot { position: absolute; top: -4px; width: 14px; height: 14px; margin-left: -7px; border-radius: 50%; background: #fff; }
.ends { display: flex; justify-content: space-between; }
.news { display: block; background: #111a29; border: 1px solid #223049; border-radius: 10px; padding: 12px 16px;
  margin-bottom: 8px; text-decoration: none !important; color: #e6edf7 !important; }
.news:hover { border-color: #f5b942; }
.news small { color: #8593a8; }
</style>
"""


def hero(info, ticker, price, prev, low, high):
    name = escape(str(info.get("longName") or info.get("shortName")))
    chips = "".join(f'<span class="chip">{escape(str(x))}</span>'
                    for x in (info.get("sector"), info.get("industry"), info.get("currency")) if x)
    move = ""
    if prev:
        d = price - prev
        move = f'<div class="move" style="color:{UP if d >= 0 else DOWN}">{"▲" if d >= 0 else "▼"} {d:+,.2f} ({d / prev:+.2%})</div>'
    spot = min(max((price - low) / (high - low), 0), 1) * 100 if high > low else 50
    return (f'<div class="hero"><div><span class="chip tick">{escape(ticker)}</span><h1>{name}</h1>{chips}</div>'
            f'<div class="range">52-WEEK RANGE<div class="bar"><div class="dot" style="left:{spot:.1f}%"></div></div>'
            f'<div class="ends"><span>{low:,.2f}</span><span>{high:,.2f}</span></div></div>'
            f'<div><div class="price">{price:,.2f}</div>{move}</div></div>')


def news_card(item, tone):
    url = str(item["url"])
    href = f'href="{escape(url)}" target="_blank" rel="noopener"' if url.startswith("http") else ""
    meta = escape(f"{item['source']} · {item['date']} · keyword tone: {tone}")
    return f'<a class="news" {href}>{escape(item["title"])}<br><small>{meta}</small></a>'
