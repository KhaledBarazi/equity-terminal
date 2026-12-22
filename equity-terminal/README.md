# Equity Research Terminal

One-ticker research: price chart, ratios, DCF (sensitivity, Monte Carlo, reverse DCF), peer comps,
risk statistics, a moving-average backtest, headlines and an analyst-style note.

## Run
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py
Tests: `pip install pytest && python -m pytest`

Optional AI note: set `ANTHROPIC_API_KEY` (paid API). Do not commit the key, and do not expose it on a public deployment where anyone can spend it.

## Method
- DCF: latest annual free cash flow, growth fading linearly to terminal growth over 5 years, Gordon terminal value.
- WACC: CAPM cost of equity (5% equity risk premium), 5.5% pre-tax cost of debt, 21% tax. These are assumptions.
- Comps: median of positive peer multiples, target excluded.
- Backtest: signal lagged one day, transaction costs included.

## Limitations
- Yahoo Finance data is unofficial, can be delayed, missing or wrong. Check key figures against filings.
- One year of FCF can be unrepresentative. Stock-based compensation is not deducted.
- The backtest is in-sample on one stock. News tone is keyword matching.

## Put it online
1. Create a GitHub repository and upload everything in this folder, including `.streamlit/`.
2. Free: at https://share.streamlit.io sign in with GitHub, create an app, pick the repo and `app.py`.
   Paid, always on: at https://render.com choose New > Blueprint and pick the repo (`render.yaml` does the rest).
3. A custom domain (e.g. yourname.com) is bought from a domain registrar and added in Render's settings.

## Validation
`pip install ta && python tools/validate.py` checks RSI/MACD against the `ta` library and tests the signals on 10 years of daily data.
Run on 21 Dec 2026, 15 assets: RSI and MACD matched after warm-up. Zones held 45.5% of the time against 46.6% for random
levels at similar distances, so **no evidence the zones predict anything**. 10 bars after RSI below 30 averaged +0.38%,
against +1.14% for all days. Samples overlap and the tickers were hand-picked, so treat these as rough.

## Analyst forecast backtest (21 Dec 2026)
Price targets at least a year old, split-adjusted. On AAPL, NVDA, JPM and WMT the typical miss was smaller than assuming
no change, but guessing "the price will rise" got the direction right more often than the targets did.
