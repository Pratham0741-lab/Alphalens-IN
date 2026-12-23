# Step 8: the final test

**Verdict under the locked rules: too few trades to judge.** The model bought 3 of the 16 hidden results. The lock asked for at least 5 trades in at least 3 quarters; there were 3 trades in 2 quarters.

**No profit was shown.** The 3 trades returned 1.34% less than the India fund EPI, on average, after costs.

The hidden results were opened once, on 23 December 2026, with the approved lock. Nothing was changed afterwards, and there is no second test.

## Results

Per trade, after costs, compared with EPI over the same days, at normal slippage.

| | Trades | Own return | Return vs EPI | 95% range (Student's t) |
|---|---|---|---|---|
| Final model | 3 | +1.16% | -1.34% | -17.3 to +14.6 |
| Buying after every result | 16 | -0.76% | -2.88% | -7.5 to +1.7 |

With doubled slippage the model's return against EPI was -1.54%, with tripled slippage -1.74%.

The other range named in the lock, redrawing whole quarters, gives -1.48 to -1.27 for the model. With only two quarters that range means nothing, and it should not be quoted.

| | Sharpe | Worst fall | Win rate | Yearly turnover |
|---|---|---|---|---|
| Final model | 0.28 | -1% | 2 of 3 | 0.50x |
| Buying after every result | -0.28 | -7% | 10 of 16 | 1.86x |

Win rate counts trades that made money in dollars. Against EPI only 1 of the model's 3 trades won. The falls are small because the money was mostly not invested.

## The three trades

| Company | Results | Bought | Sold | Own return | EPI | Difference |
|---|---|---|---|---|---|---|
| HDFC Bank | 17 Jan 2026 | 20 Jan | 18 Feb | +1.5% | +3.0% | -1.5% |
| HDFC Bank | 18 Jul 2026 | 20 Jul | 17 Aug | -6.4% | +1.3% | -7.7% |
| Infosys | 23 Jul 2026 | 24 Jul | 21 Aug | +8.4% | +3.2% | +5.2% |

## The 13 results it did not buy

| Company | Results | Difference vs EPI | | Company | Results | Difference vs EPI |
|---|---|---|---|---|---|---|
| Infosys | 14 Jan 2026 | -22.2% | | Wipro | 16 Jul 2026 | +4.6% |
| Wipro | 16 Jan 2026 | -15.0% | | Dr Reddy's | 22 Jul 2026 | +0.8% |
| ICICI Bank | 17 Jan 2026 | -0.2% | | HDFC Bank | 17 Oct 2026 | +7.4% |
| Dr Reddy's | 21 Jan 2026 | +4.2% | | Dr Reddy's | 23 Oct 2026 | -1.0% |
| Wipro | 16 Apr 2026 | -11.9% | | Infosys | 23 Oct 2026 | -12.3% |
| HDFC Bank | 18 Apr 2026 | -3.9% | | | | |
| Infosys | 23 Apr 2026 | +2.0% | | | | |
| Dr Reddy's | 12 May 2026 | +5.4% | | | | |

It stayed out of four large losses, but also out of several gains. The bought results did 1.9 points better than the others, with a range of -10.4 to +14.2. That is far too wide to call skill.

## Why so few trades

The model buys when its forecast is above the middle forecast of the training years. Most results in the hidden year were weaker than the usual result in training, so 13 of 16 fell below that line. No input was at fault: only one of the 96 input values was missing.

**The expectation given with the lock was wrong.** `reports/step8/LOCK.md` assumed about half of the results would be bought, as in the past, so about 9. The trial calculation behind it (`scripts/step8/pass_mark_check.py`) put the chance of too few trades at only 1 to 2%, and it happened.

## What the whole project shows

- **On the visible years there was no profit.** 291 results from 2014 to 2025: -0.53% per trade against EPI, 95% range -1.64 to +0.62.
- **Text, charts and PatchTST did not help** in the tests fixed beforehand.
- **The hidden year neither confirms nor contradicts this.** It is too small to do either.

So the answer to the question of the project is: **with these companies and this data, no profitable drift after results was found.** It does not prove that none exists, for other companies, more data or another holding time.

## Checks

- Every forecast, decision, cost and return of the 16 results was recomputed with separate code. All agree.
- The locked files were unchanged when the test ran. All 173 tests pass.
- The lock was written before the opening, by the times stored in both files. The project was not committed to git before the test, so there is no outside proof of that order.

All numbers are in `reports/final/results.json`, the receipt of the opening in `reports/final/holdout_opened.json`, and the locked rules in `config/final_model_lock.yaml`.
