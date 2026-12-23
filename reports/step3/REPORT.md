# Step 3: the simple model

**Result: no profit found.** The model does not beat the India fund (EPI) after costs, and does not beat buying after every result.

The tests were written in `config/step3.yaml` before any was run. The run script refuses to start if that file changes. Each test was run once.

## What was tested

- **Period:** 291 results from 2014 to 2025. For each year, the model learned only from earlier trades that had ended at least 20 trading days before the year began.
- **Inputs:** six numbers from the results: income growth, net profit change, pre-tax profit change, size of the surprise, change from the previous quarter, and whether growth is speeding up. No prices, text or charts.
- **Trade:** buy the US-listed share at the next day's open, hold 20 trading days.

## Main result: average return per trade after costs, minus EPI

| Strategy | Trades | 1x slippage | 95% range | 2x | 3x |
|---|---|---|---|---|---|
| **Simple model (ridge)** | 165 | **-0.53%** | -1.64% to +0.62% | -0.75% | -0.97% |
| Second model (trees) | 170 | -0.08% | -1.13% to +0.97% | -0.31% | -0.54% |
| Buy after every result | 291 | -0.37% | -1.14% to +0.40% | -0.60% | -0.83% |
| Buy only big positive surprises | 84 | -0.42% | -1.77% to +0.94% | -0.63% | -0.84% |

No strategy is above zero at any slippage level, and no range at 1x excludes zero. At 3x, buying after every result is clearly negative (-1.60% to -0.06%).

## The two decisions fixed beforehand

| Question | Needed | Answer |
|---|---|---|
| Is there a profit? | Range above zero at 1x and 2x | **No** |
| Does the model add value over buying every result? | Range of the difference above zero | **No:** -0.15%, range -0.94% to +0.64% |

Against buying only big surprises, the model's difference is -0.11%, range -1.14% to +0.99%.

## Can the numbers predict anything at all?

A link of 0 means no connection between the forecast and what happened; 1 means a perfect one.

| Forecast | Link | 95% range |
|---|---|---|
| Simple model | -0.04 | -0.18 to +0.10 |
| Second model | +0.07 | -0.07 to +0.20 |
| Size of the surprise alone | +0.06 | -0.06 to +0.17 |

The simple model was also trained 500 times on shuffled returns, where nothing real can be learned. 55% of those did as well or better. So it learned nothing useful.

## Costs are not the only reason

Average per trade against EPI, **before** costs (description only):

| Strategy | Average | 95% range |
|---|---|---|
| Simple model | -0.22% | -1.33% to +0.93% |
| Second model | +0.24% | -0.80% to +1.29% |
| Buy after every result | -0.04% | -0.80% to +0.74% |
| Big surprises | -0.14% | -1.51% to +1.22% |

Buying after every result earned almost exactly what EPI did. There was no clear drift for costs to eat up.

## The account view (1x slippage, $100,000, a tenth in each trade)

| | Simple model | Second model | Buy every result | Big surprises | EPI held throughout |
|---|---|---|---|---|---|
| Yearly return | -0.3% | 0.0% | +0.2% | 0.0% | +10.3% |
| Sharpe | -0.06 | 0.02 | 0.07 | 0.02 | 0.57 |
| Worst fall | -18% | -18% | -26% | -10% | -50% |
| Win rate | 49% | 49% | 49% | 49% | - |
| Money invested on average | 11% | 11% | 20% | 6% | 100% |
| Turnover per year | 1.4x | 1.4x | 2.5x | 0.7x | - |

EPI is not a like-for-like comparison here: it is always fully invested, while the strategies hold mostly idle cash that earns nothing. The per-trade table above is the fair one.

## By year and company (simple model, 1x, minus EPI; description only)

| Year | Trades | Average | | Company | Trades | Average |
|---|---|---|---|---|---|---|
| 2014 | 16 | -0.6% | | HDFC Bank | 44 | +0.1% |
| 2015 | 18 | -0.3% | | ICICI Bank | 33 | -0.6% |
| 2016 | 11 | -1.8% | | Infosys | 24 | +0.5% |
| 2017 | 17 | +0.4% | | Wipro | 21 | +2.7% |
| 2018 | 10 | +2.0% | | Dr Reddy's | 17 | -0.8% |
| 2019 | 17 | -0.2% | | Tata Motors | 17 | -4.5% |
| 2020 | 12 | -3.7% | | Vedanta | 9 | -5.6% |
| 2021 | 18 | -1.3% | | | | |
| 2022 | 15 | +0.6% | | | | |
| 2023 | 14 | +0.4% | | | | |
| 2024 | 10 | -2.8% | | | | |
| 2025 | 7 | +0.7% | | | | |

These groups are tiny. Wipro's +2.7% is not a reason to trade only Wipro: with seven companies, one will look good by luck.

## What this does and does not mean

- **It does not prove there is no drift.** For the simple model, the range allows anything from a 1.6% loss to a 0.6% gain per trade. A larger average gain is unlikely; a small one cannot be ruled out.
- **The first US reaction is missed**, because the trade enters the day after the results. Any quick move is already over.
- **These are large, closely followed companies.** Drift is usually reported to be stronger in smaller ones, which this dataset does not cover.
- **"Surprise" is measured against last year**, not against analysts' forecasts, because the dataset has no analyst forecasts. A free source for them has not been looked for.
- **No sector comparison** was made: no matching US-listed fund for each Indian sector.

## Checks

- 106 automated tests pass. They include: the model finds a planted link, finds nothing in pure noise, and gives the same forecasts when all later data is deleted.
- The real inputs passed the future-peeking check on 60 results.
- Four Vedanta quarters after its 2013 merger have no meaningful "last year", so those comparisons count as missing. This rule was fixed before the run.
- All 4 experiments at 3 slippage levels are in `reports/experiments.jsonl`. **Experiments so far: 4.**
- The hidden period was not touched.
