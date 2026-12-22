"""Look and feel: light theme, cards with hover explanations, header and news."""
from html import escape

from terminal import explain

UP, DOWN, ACCENT, BLUE, VIOLET, AMBER = "#0f9d76", "#e5484d", "#4f46e5", "#0ea5e9", "#9333ea", "#d97706"
COLORWAY = [ACCENT, BLUE, AMBER, VIOLET, UP]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, .stApp, button, input { font-family: 'Plus Jakarta Sans', system-ui, sans-serif; }
html { scroll-behavior: smooth; }
.stApp { background: linear-gradient(180deg,#eef2ff 0, #f8fafc 420px); }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; max-width: 1240px; }
.brand { font-weight: 800; font-size: 1.35rem; color: #1e1b4b; padding-top: 4px; }
.brand span { color: #4f46e5; }
.hero { display: flex; flex-wrap: wrap; gap: 24px; justify-content: space-between; align-items: center; color: #fff;
  background: linear-gradient(120deg,#4f46e5,#7c3aed 55%,#0ea5e9); border-radius: 22px; padding: 26px 30px; margin: 8px 0 14px;
  box-shadow: 0 14px 34px #4f46e533; }
.hero h1 { font-size: 1.9rem; margin: 6px 0; padding: 0; color: #fff; }
.chip { display: inline-block; background: #ffffff2b; border-radius: 99px; padding: 3px 11px; margin-right: 6px; font-size: .76rem; }
.price { font-weight: 800; font-size: 2.6rem; text-align: right; }
.move { display: inline-block; float: right; background: #fff; border-radius: 99px; padding: 2px 12px; font-weight: 700; }
.range { min-width: 230px; font-size: .75rem; }
.bar { position: relative; height: 6px; border-radius: 9px; margin: 9px 0; background: #ffffff55; }
.dot { position: absolute; top: -4px; width: 14px; height: 14px; margin-left: -7px; border-radius: 50%; background: #fff; }
.ends { display: flex; justify-content: space-between; }
.nav { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0 4px; }
.nav a { background: #fff; border: 1px solid #e2e8f0; border-radius: 99px; padding: 6px 16px; text-decoration: none !important;
  color: #334155 !important; font-weight: 600; font-size: .86rem; }
.nav a:hover { border-color: #4f46e5; color: #4f46e5 !important; }
.grid { display: grid; grid-template-columns: repeat(auto-fill,minmax(190px,1fr)); gap: 12px; margin: 6px 0 14px; }
.card { position: relative; background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 14px 16px; outline: none; }
.card:hover, .card:focus { border-color: #4f46e5; box-shadow: 0 8px 22px #4f46e51f; }
.card .label { color: #64748b; font-size: .76rem; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; }
.card .value { color: #0f172a; font-size: 1.55rem; font-weight: 700; }
.card .read { color: #4f46e5; font-size: .78rem; min-height: 1.1em; }
.card .tip { visibility: hidden; opacity: 0; position: absolute; z-index: 50; left: 0; top: calc(100% + 6px); width: 260px;
  background: #1e1b4b; color: #fff; border-radius: 12px; padding: 11px 13px; font-size: .8rem; line-height: 1.45; transition: opacity .12s; }
.card:hover .tip, .card:focus .tip { visibility: visible; opacity: 1; }
.news { display: block; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 13px 17px; margin-bottom: 8px;
  text-decoration: none !important; color: #0f172a !important; }
.news:hover { border-color: #4f46e5; }
.news small { color: #64748b; }
</style>
"""


def cards(items):
    """items: (label, raw value, formatted value). Hover a card to read what it means."""
    html = ""
    for label, raw, shown in items:
        tip = explain.E.get(label, ("", None))[0]
        read = explain.verdict(label, raw)
        html += (f'<div class="card" tabindex="0"><div class="label">{escape(label)} ⓘ</div><div class="value">{escape(shown)}</div>'
                 f'<div class="read">{escape(read)}</div><div class="tip">{escape(tip)}</div></div>')
    return f'<div class="grid">{html}</div>'


def signal(title, reading, tip):
    label, tone, detail = reading
    color = {"good": UP, "bad": DOWN, "warn": AMBER, "neutral": "#475569"}[tone]
    return (f'<div class="card" tabindex="0" style="margin-bottom:12px"><div class="label">{escape(title)} ⓘ</div>'
            f'<div class="value" style="color:{color};font-size:1.15rem">{escape(label)}</div>'
            f'<div class="read">{escape(detail)}</div><div class="tip">{escape(tip)}</div></div>')


def hero(info, ticker, price, prev, low, high):
    name = escape(str(info.get("longName") or info.get("shortName") or ticker))
    chips = "".join(f'<span class="chip">{escape(str(x))}</span>'
                    for x in (ticker, info.get("sector"), info.get("industry"), info.get("currency")) if x)
    move = ""
    if prev:
        d = price - prev
        move = f'<div class="move" style="color:{UP if d >= 0 else DOWN}">{"▲" if d >= 0 else "▼"} {d:+,.2f} ({d / prev:+.2%})</div>'
    spot = min(max((price - low) / (high - low), 0), 1) * 100 if high > low else 50
    return (f'<div class="hero"><div><h1>{name}</h1>{chips}</div>'
            f'<div class="range">52-WEEK RANGE<div class="bar"><div class="dot" style="left:{spot:.1f}%"></div></div>'
            f'<div class="ends"><span>{low:,.2f}</span><span>{high:,.2f}</span></div></div>'
            f'<div><div class="price">{price:,.2f}</div>{move}</div></div>')


def news_card(item, tone):
    url = str(item["url"])
    href = f'href="{escape(url)}" target="_blank" rel="noopener"' if url.startswith("http") else ""
    meta = escape(f"{item['source']} · {item['date']} · keyword tone: {tone}")
    return f'<a class="news" {href}>{escape(item["title"])}<br><small>{meta}</small></a>'
