# Step 5: does the text of the filings help?

**Result: no.** None of the three text models beat the Step 3 model by the agreed margin, and none made money compared with the India fund (EPI). No text score goes forward to the final model.

## Results

All models are compared on the same 196 results from 2014 to 2025 that had usable text. Returns are per trade, after costs, compared with holding EPI over the same days.

| Model | Trades | Return vs EPI | 95% range | Better than Step 3 model by | 99% range | Win? |
|---|---|---|---|---|---|---|
| Step 3 model (numbers only) | 107 | -1.37% | -2.61 to -0.05 | | | |
| T1: with FinBERT | 94 | -1.01% | -2.37 to +0.30 | +0.36 | -0.89 to +1.37 | No |
| T2: with Qwen | 99 | -0.63% | -2.03 to +0.86 | +0.73 | -0.29 to +2.11 | No |
| T3: with both | 91 | -0.62% | -2.11 to +1.01 | +0.74 | -0.24 to +2.48 | No |
| Buying after every result | 196 | -0.45% | -1.29 to +0.41 | | | |

To win, the whole 99% range had to be above zero. At the looser 95% level all three would have failed too (Qwen: -0.11 to +1.82). Doubling or tripling slippage changes nothing in the comparison.

**The improvements look like luck, not signal:**

- The scores have almost no link with what happened next: +0.06 for FinBERT and +0.01 for Qwen, where 0 means none and 1 means perfect.
- The Step 3 model happened to do badly on these 196 results. Changing some of its choices could easily look like progress. All three text models still did worse than simply buying after every result.
- The text changed 25 to 36 of the 196 decisions. Random numbers used in a trial run changed 24 to 37.

| Model | Sharpe | Worst fall | Win rate | Yearly turnover |
|---|---|---|---|---|
| Step 3 model | -0.28 | -16% | 48% | 0.95x |
| T1 | -0.32 | -15% | 46% | 0.82x |
| T2 | 0.02 | -14% | 49% | 0.89x |
| T3 | -0.09 | -15% | 47% | 0.80x |

## Before and after each model became public

| Model | Period | Results | Link with outcome | 95% range |
|---|---|---|---|---|
| FinBERT | before 2020 | 114 | +0.05 | -0.17 to +0.25 |
| FinBERT | 2020 onwards | 82 | +0.07 | -0.09 to +0.26 |
| Qwen3 | before 29 Apr 2025 | 189 | +0.02 | -0.12 to +0.17 |
| Qwen3 | after | 5 | too few to say | No trades by either model |

Qwen may remember the past, but if so it did not help.

## How good were the scores?

**Qwen's quotes.** Of 1,245 answers, 1,084 had a quote found word for word and were used. 111 quotes were not in the text and 50 were empty, so those answers were dropped.

**30 answers read by hand**, before any return was seen. 27 had a real quote; in 17 of those the quote supported the score. The rest leaned on things like legal small print, or missed the point. Qwen also gave the top score for outlook in 191 of 220 answers, so it hardly tells results apart.

**Hidden names.** Asked to name the company on 50 hidden texts, Qwen was right on 15, mostly Dr Reddy's (6 of 7) and Tata Motors (5 of 13), whose business gives them away. It got the year right on 7.

## What to keep in mind

- **The text is thin.** Mostly press releases, notes and auditors' letters, written by the companies themselves. There were hardly any call transcripts before the trade.
- **196 results, not 208.** The approved list expected 208. That count included SEC cover sheets; without them 12 results had fewer than 150 words of real text. This was settled before any score was compared with a return.
- **Wipro is almost absent** (2 results), because its filings reach the SEC days later.
- **A small effect could be missed.** The test could only confirm an improvement of roughly 1 to 1.4 points per trade or more.
- **The prompt was not tuned.** A better prompt or a larger model might score the texts better. Trying again on the same results is not allowed by our rules.
- **Hiding is not perfect.** One name, "eHDFC", was found and fixed during the Qwen run, before any result; the 5 texts it changed were read again. A few car names made of ordinary words, such as Discovery, remained.

## Checks

- The run rebuilt the Step 3 model and its returns exactly before comparing anything.
- Only filings the SEC accepted before the US open of the trade were used. This is tested.
- The settings were written down in `config/step5.yaml` first, and the script refuses to run if they change.
- 157 automated tests pass. The hidden period was not touched.
- **Experiments so far: 7** (4 in Step 3, 3 here), all in `reports/experiments.jsonl`.

## Running it

FinBERT used 0.6 GB of graphics memory and Qwen 6.2 GB. The Qwen run was cut off twice. Windows was close to its memory limit because other programs held most of it, which may be why. It was finished in short stretches that check free memory before each text and unload Qwen when it runs low. This does not change its answers.
