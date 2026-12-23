# Step 2: the backtester

**Status: built, all gate checks passed.** No real strategy has been tested yet. The average result of the real trades was not calculated or looked at.

## What a trade costs

| Cost | Amount | Source |
|---|---|---|
| Commission | $0.005 a share, at least $1, at most 1% of the trade, on each side | Interactive Brokers, IBKR Pro Fixed |
| SEC fee, on sales | $0 to $27.80 per $1 million, by date | SEC fee rate advisories |
| FINRA fee, on sales | $0.000075 to $0.000166 a share, by date | FINRA notices and SEC releases |
| Depositary fee | $0.05 a share per year, for the days held | Highest figure in the companies' annual reports ($0.01 to $0.05) |
| Slippage, each side | 1 cent a share or 0.10% of the price, whichever is larger. Tested at 1x, 2x and 3x | **Assumption** |

Every rate and its start date is in `config/costs.yaml`. Trades are $10,000 each.

**Average cost of a full trade (buy and sell):**

| Share | 1x slippage | 2x | 3x |
|---|---|---|---|
| HDFC Bank | 0.23% | 0.44% | 0.64% |
| Dr Reddy's | 0.24% | 0.44% | 0.64% |
| Infosys | 0.27% | 0.48% | 0.68% |
| Tata Motors | 0.28% | 0.49% | 0.70% |
| ICICI Bank | 0.30% | 0.51% | 0.72% |
| Vedanta/Sterlite | 0.39% | 0.63% | 0.87% |
| Wipro | 0.56% | 0.88% | 1.21% |
| **All, random trades** | **0.32%** | **0.55%** | **0.78%** |

Wipro costs most because its share price is low, so one cent is a bigger part of it.

## Gate checks

| Requirement | Result |
|---|---|
| Costs match a broker | Passed. All four worked examples Interactive Brokers publishes, and its current SEC and FINRA rates. These are published figures, not a live calculator |
| Random trades lose about their costs | Passed at 1x, 2x and 3x (below) |
| Planted future-peeking errors are caught | Passed, all 10 planted cases |
| No-trading-day cases | Passed, 5 cases |

**Random trades.** 20,000 random share-and-day picks at each level, compared with the average of all the shares over the same days:

| Slippage | Average cost | Result against the average share | 95% range |
|---|---|---|---|
| 1x | 0.32% | -0.35% | -0.44% to -0.25% |
| 2x | 0.55% | -0.55% | -0.66% to -0.44% |
| 3x | 0.78% | -0.73% | -0.82% to -0.65% |

**Agreement with the dataset.** All 392 stored trades were run through the backtester. Before costs, every return and every exit day matches the dataset, which is calculated by separate code.

**Planted mistakes that were caught:** a decision dated on the entry day, during it, after it, or with no date; and features using the entry day's price, the next quarter's profit, the trade's own result, an average over all years, smoothing that looks both ways, and scaling by the final price.

**Days without trading:** a buy is skipped and logged when there is no price or no volume. A sale waits for the next day with trading. If the share never trades again, it is sold at its last close. None of these happen in the 392 real trades.

## How it works

- Every trade is measured on its own at $10,000. That gives the main result: the average return per trade after costs.
- A $100,000 account runs alongside it with up to 10 trades open, a tenth of the account in each. It gives Sharpe, worst fall and turnover. Idle cash earns nothing.
- 95% ranges redraw whole calendar quarters together, because trades from one results season move together. In a simulation with a known answer, the range held the truth about 95% of the time.

## Limits

1. **Slippage is an assumption.** Spreads estimated from daily highs and lows suggest about 0.2-0.3% per side by one method, and anywhere from 0 to 0.45% by a noisier one. Both tend to read too high for heavily traded shares. The 3x level (0.30% or 3 cents) covers most of these, so read all three levels.
2. **Today's commission is used for every year.** Older prices were not checked.
3. **Taxes and currency exchange are left out.** An investor in India would pay both.
4. **A small edge cannot be detected.** With 392 trades, the 95% range on the average return against EPI is about plus or minus 0.7 percentage points a trade. This comes from the same shares with entry days moved at random. A strategy that takes only half the trades would have a range of about plus or minus 1 point.
