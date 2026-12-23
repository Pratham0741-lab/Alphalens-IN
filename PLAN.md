# AlphaLens-IN: plan

**Goal:** test whether stock moves after Indian companies' quarterly results can be predicted, and whether any profit survives costs. Research only, no live trading.

**Trade tested:** buy the company's US-listed share at the first US market open on a later day than the results, hold for 20 trading days. In dollars.

**Status:** all steps, 0 to 9, are done, all 10 experiments used. Step 3 found no profit (`reports/step3/REPORT.md`); scanned pages, text, charts and PatchTST did not change that (`reports/step4` to `reports/step7`). The final test was opened once on 23 Dec 2026: 3 trades, too few to judge, no profit shown (`reports/final/REPORT.md`). The Streamlit app opens with `.\.venv\Scripts\streamlit.exe run app.py` (`reports/step9/REPORT.md`). Nothing planned is left.

## Fixed decisions

| Decision | Value |
|---|---|
| Hidden period | Results announced 15 Nov 2025 to 14 Nov 2026, both dates included |
| Universe | Infosys, Wipro, HDFC Bank, ICICI Bank, Dr Reddy's, Tata Motors, Vedanta/Sterlite, each only while in the Nifty 50. Was Nifty 200; reduced because free sources forbid downloading it |
| Prices | US-listed shares of these companies, because no permitted source for NSE prices was found without an account. Approved 22 Dec 2026 |
| Data budget | Free sources only. If terms forbid downloading, propose a smaller legal dataset and stop for approval |
| No profit in Step 3 | Continue through all steps anyway and report it as a research result |
| VRAM | 6 GB target, 7.5 GB hard stop |
| RAM / disk | 16 GB / 40 GB |

## Steps

### 0. Setup
Check PyTorch, CUDA, OCR and Qwen (4-bit, about 8B or smaller). One model on the GPU at a time. Small batches, mixed precision, gradient accumulation.
**Move on when:** every model runs correctly under 7.5 GB VRAM and 16 GB RAM, and the hidden-period lock passes its tests. **Stop and show results.**

### 1. Data
**1a.** Report what each source offers for prices, results, announcement times, past index members and total return indices: coverage, history and download terms. Don't scrape sites that forbid it. **Stop for approval.**

**1b.** Build the dataset. Include removed, merged and delisted companies. Adjust returns for splits, bonuses and dividends; keep raw prices for fills and circuits. Store numbers as first reported. Unreliable time means public after market close that day; doubtful date means the event is left out and counted. Store the hidden period separately.
**Move on when:** 50 random events pass a hand check, member lists match official records, missing data is reported by year.

### 2. Backtester
US trading charges confirmed from official sources and stored by date. Slippage at 1x, 2x, 3x. US shares have no daily upper circuit, so instead: skip and log a buy on a day without trading, and hold until a sale is possible at exit.
**Move on when:** costs match a broker calculator, random trades lose about their costs relative to the market, planted future-peeking errors are caught, no-trading-day cases pass.

### 3. Simple model
Results numbers only. Compare with a US-listed India fund (EPI), the stock's sector if a fair one is found, buying every event equally, and buying the biggest positive surprises. Train on the past, test on later periods, gap of at least 20 trading days.
**Move on when:** all four comparisons are reported after costs with 95% ranges. Show the result, good or bad, then continue.

### Before Steps 4-7
Write the full list of experiments first. Count every one. No additions made because a result looked close to profitable.

### 4. PDFs
Read missing or older results. Check income minus expenses against profit before tax and exceptional items. Banks get their own rules.
**Move on when:** at least 98% of key numbers match on a test set; failed checks are flagged, not used.

### 5. Text
Compare FinBERT, Qwen and both. Hide company names and dates. Qwen must support each answer with a quote found in the text. Use transcripts only after publication. Report events after each model's training cutoff separately.
**Move on when:** added value after costs is reported with 95% ranges, overall and after the cutoff.

### 6. Charts
ResNet-18 against a simple model given the same price history as numbers. Train only on data from before each test period.
**Move on when:** the comparison is done. Charts stay only if they win.

### 7. Volatility
PatchTST against a standard simple method (HAR).
**Move on when:** the better method is chosen; if unclear, use the simple one.

### 8. Combine
Add one part at a time in a fixed order, then remove each part once. Lock the model, settings and pass mark in `config/final_model_lock.yaml`. Open the hidden period once.
**Move on when:** the lock is dated before the test and the result is reported unchanged.

### 9. Dashboard
Results, ranges, reasons for each trade, PDF checker, experiment log.
**Move on when:** it opens with one command and matches the final report.

## Comparisons
Compare with EPI, dividends included, in dollars over the same days. No matching US-listed fund for each Indian sector was found; if that stays so, say so and drop the sector comparison.

## Reporting (Steps 3-9)
- 95% range on every main result, from a block bootstrap by date.
- Return after costs, Sharpe, worst fall, win rate, turnover, number of trades.
- Every experiment logged, including failures, with the total stated.

## Rules we won't break
1. Never use information that wasn't public at that moment.
2. Use only companies that were in the index on that date.
3. Code refuses to load the hidden period before Step 8, and a test proves it.
4. Any event whose 20-day holding period touches the hidden period is left out of training and tuning.
5. Never change the model after seeing the hidden period.
6. Count every cost.
7. Show the range of uncertainty with every main result.
8. Qwen doesn't predict prices or supply financial numbers.
9. Report honestly, even if the strategy loses money.
