# Fixed experiments for Steps 4-7

**Status: approved on 22 Dec 2026, now fixed.** The exact settings are in `config/steps4to7.yaml`.

Six new experiments, ten in total with the four from Step 3.

| # | Step | Question | Wins only if |
|---|---|---|---|
| - | 4 PDFs | Can the numbers be read from scanned pages? | At least 98% right on 70 pages. Not an experiment on returns |
| T1 | 5 Text | Does FinBERT's score of the text help the Step 3 model? | It beats the Step 3 model |
| T2 | 5 Text | Do Qwen's answers help it? | It beats the Step 3 model |
| T3 | 5 Text | Do both together help it? | They beat the Step 3 model |
| C1 | 6 Charts | Can ResNet-18 predict from chart pictures? | It beats C2 **and** buying after every result |
| C2 | 6 Charts | Can a simple model predict from the same prices as numbers? | This is the bar for C1 |
| V1 | 7 Volatility | Does PatchTST forecast the size of moves better than HAR, the standard simple method? | Its error is clearly lower; otherwise HAR is used |

## Rules for all of them

- **Same data:** the 392 results from Step 1b, frozen. Same test years (2014-2025), same trade, same costs as Step 3.
- **Stricter bar:** the 99% range must be above zero, not 95%. With six tries, a 95% bar would too often be passed by luck.
- **No second chances:** no new prompts, inputs, settings or dates after a result is seen. Bugs may be fixed and rerun, and that is logged.
- **Everything is reported**, including failures.
- **The hidden period stays closed.** The 2014-2025 test years have already been used once, in Step 3, so only the hidden test is truly fresh.

## What the data allows

| Step | What was found | What follows |
|---|---|---|
| 4 | None of the 36 filings saved in full holds a PDF. For the rest only the first part was saved, so PDFs there are not ruled out | The test pages are made from our own filings, where the right numbers are known. It tests the reader; it adds no results |
| 5 | 208 of the 291 test results have text that was provably public before the trade. Wipro has almost none, because its filings reach the SEC days later | The text tests use those 208 |
| 5 | Only 5 results with text come after Qwen3 was released (29 Apr 2025) | No firm answer is possible on whether Qwen just remembers the past. The 5 are shown separately |
| 5 | 93 results with text come after 2019, the year FinBERT was published | FinBERT can be checked properly for this |
| 6 | 392 results are too few to train a picture model | It learns from ordinary days of the same shares, then is tested on results days |

## What to expect

Probably no winners. Step 3 found nothing for these parts to build on. With 208 to 291 trades, only an improvement of roughly 1.0 to 1.3 percentage points per trade or more could pass the 99% bar. A smaller real one would be missed.

If nothing wins, the Step 3 model alone gets the single hidden test in Step 8, and the report says so.

## Order of work

Steps 4, 5, 6, 7, one at a time, stopping after each with its result. One model on the graphics card at a time, under 7.5 GB.
