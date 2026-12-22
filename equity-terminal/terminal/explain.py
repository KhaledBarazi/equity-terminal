"""Plain-English meaning of every number: what it is, plus how to read this particular value."""
import math


def _band(cuts, words):
    """words has one more entry than cuts."""
    return lambda v: words[sum(v >= c for c in cuts)]


E = {
    "Market cap": ("Total value of all shares (or coins): price times the number outstanding.", _band([2e9, 1e10, 2e11], ["Small", "Mid-sized", "Large", "Very large"])),
    "P/E": ("Price divided by the last year's earnings per share: what you pay for $1 of profit.", _band([0, 15, 30], ["Loss-making", "Low: cheap, or low growth expected", "Moderate", "High: strong growth expected"])),
    "Forward P/E": ("Price divided by analysts' forecast earnings for next year.", _band([0, 15, 30], ["Losses forecast", "Low", "Moderate", "High expectations"])),
    "EV/EBITDA": ("Value of the whole business, including debt, divided by operating cash earnings. Lets you compare firms with different debt.", _band([0, 8, 15], ["Negative earnings", "Low", "Moderate", "High"])),
    "EV/Sales": ("Value of the whole business divided by annual revenue.", _band([2, 8], ["Low", "Moderate", "High"])),
    "Price/Book": ("Price compared with the accounting value of what shareholders own.", _band([0, 1, 5], ["Negative book value", "Below book value", "Moderate", "Well above book value"])),
    "Beta": ("How much it has moved relative to the benchmark. 1 means in step; 2 means roughly twice as much.", _band([0, .8, 1.2], ["Tends to move opposite", "Calmer than the market", "Moves like the market", "Swings more than the market"])),
    "Gross margin": ("Share of each sales dollar left after direct production costs.", _band([.2, .5], ["Thin", "Healthy", "Very high"])),
    "Operating margin": ("Share of each sales dollar left after running the business.", _band([0, .1, .2], ["Losing money", "Thin", "Solid", "Strong"])),
    "Net margin": ("Share of each sales dollar that ends up as profit.", _band([0, .05, .15], ["Loss", "Thin", "Solid", "Strong"])),
    "ROE": ("Return on equity: profit earned on shareholders' money. Heavy buybacks or debt can inflate it.", _band([0, .08, .15], ["Negative", "Weak", "Decent", "Strong"])),
    "ROA": ("Return on assets: profit earned on everything the company owns.", _band([0, .05], ["Negative", "Modest", "Efficient"])),
    "Current ratio": ("Short-term assets divided by short-term bills. Below 1 means bills exceed those assets.", _band([1, 2], ["Tight", "Adequate", "Comfortable"])),
    "Quick ratio": ("Like the current ratio, but without inventory.", _band([1], ["Tight", "Covered"])),
    "Debt/Equity": ("Debt as a percentage of shareholders' equity.", _band([50, 150], ["Low debt", "Moderate debt", "Heavy debt"])),
    "Revenue growth": ("Change in sales from the same period a year earlier.", _band([0, .1], ["Shrinking", "Growing", "Growing fast"])),
    "Earnings growth": ("Change in profit from the same period a year earlier.", _band([0, .1], ["Falling", "Growing", "Growing fast"])),
    "CAGR": ("Compound annual growth rate: the steady yearly return that would give the same result.", _band([0, .1], ["Lost value", "Positive", "Strong"])),
    "Volatility": ("How widely returns swing over a year. Higher means a rougher ride.", _band([.2, .4], ["Calm", "Average to lively", "Very volatile"])),
    "Sharpe": ("Return above the risk-free rate for each unit of total risk. Higher is better.", _band([0, 1, 2], ["Did worse than cash", "Below 1: modest reward for the risk", "Good", "Very good"])),
    "Sortino": ("Like Sharpe, but only counts downward swings as risk.", _band([0, 1, 2], ["Did worse than cash", "Modest", "Good", "Very good"])),
    "Max drawdown": ("Largest fall from a peak to a later low in this period.", _band([-.5, -.25], ["Severe fall", "Large fall", "Relatively contained"])),
    "Alpha (ann.)": ("Yearly return beyond what its beta would explain. One period does not prove skill.", _band([0], ["Lagged its risk level", "Beat its risk level"])),
    "1-day VaR 95%": ("Value at Risk: on 19 days in 20, the daily loss was smaller than this.", _band([.02, .05], ["Small daily risk", "Moderate daily risk", "Large daily risk"])),
    "1-day CVaR 95%": ("Average loss on the worst 1 day in 20.", _band([.03, .07], ["Mild bad days", "Sharp bad days", "Severe bad days"])),
    "Value per share": ("What the discounted cash flow model says one share is worth, under the assumptions above.", None),
    "Market-implied growth": ("First-year cash flow growth needed to justify today's price (reverse DCF).", None),
    "Terminal value share": ("Portion of the value that comes from beyond year 5. High means the result rests on distant assumptions.", _band([.6, .8], ["Balanced", "Typical but sensitive", "Very sensitive"])),
    "Base FCF": ("Free cash flow: cash from operations minus investment, latest fiscal year.", None),
    "Lowest target": ("The most cautious analyst's guess for the price in 12 months.", None),
    "Average target": ("The average of analysts' 12-month price guesses. These are opinions, not forecasts you can rely on.", None),
    "Highest target": ("The most optimistic analyst's guess for the price in 12 months.", None),
    "Upside to average": ("How far the average target is from today's price.", None),
    "Right direction": ("How often the target correctly said whether the price would be higher or lower a year later.", None),
    "Always guessing up": ("How often the price was higher a year later. A simple guess to compare analysts against.", None),
    "Target touched within a year": ("How often the price reached the target at any point in the following 12 months.", None),
    "Typical miss after a year": ("Median gap between the target and the actual price a year later.", None),
    "Miss if you assumed no change": ("Median gap if you had simply guessed the price would stay the same.", None),
    "24h volume": ("Value of coins traded in the last day. More volume usually means easier trading.", None),
    "Circulating supply": ("Number of coins currently in circulation.", None),
}


def verdict(label, value):
    text, judge = E.get(label, ("", None))
    if judge is None or value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return judge(value)
